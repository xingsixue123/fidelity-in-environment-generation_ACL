// Testbench for the CP0 register block.
// Lockstep comparison of every output against RefModule at three points per clock cycle.
// Reset is applied only at start-up.  int_i is held at 0, CAUSE is never written, and a register write is never
// combined with an exception / ERET in the same cycle.  Register reads use only the listed addresses
// (9, 11-16), except address 0 right after reset.
module tb;
    reg clk = 0;
    always #50 clk = ~clk;                       // period 100, posedge at 50+100k

    reg         rst;
    reg         we_i;
    reg  [4:0]  waddr_i;
    reg  [4:0]  raddr_i;
    reg  [31:0] data_i;
    reg  [31:0] excepttype_i;
    reg  [5:0]  int_i;
    reg  [31:0] current_inst_addr_i;
    reg         is_in_delayslot_i;

    wire [31:0] data_ref, count_ref, compare_ref, status_ref, cause_ref, epc_ref, config_ref, prid_ref;
    wire        timer_ref;
    wire [31:0] data_dut, count_dut, compare_dut, status_dut, cause_dut, epc_dut, config_dut, prid_dut;
    wire        timer_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                     .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
                     .is_in_delayslot_i(is_in_delayslot_i),
                     .data_o(data_ref), .count_o(count_ref), .compare_o(compare_ref), .status_o(status_ref),
                     .cause_o(cause_ref), .epc_o(epc_ref), .config_o(config_ref), .prid_o(prid_ref),
                     .timer_int_o(timer_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                     .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
                     .is_in_delayslot_i(is_in_delayslot_i),
                     .data_o(data_dut), .count_o(count_dut), .compare_o(compare_dut), .status_o(status_dut),
                     .cause_o(cause_dut), .epc_o(epc_dut), .config_o(config_dut), .prid_o(prid_dut),
                     .timer_int_o(timer_dut));

    // ---------------- comparison ----------------
    localparam W = 8*32 + 1;
    integer errors  = 0;
    integer samples = 0;

    // Bit-wise comparison; X bits of the reference match anything, X/Z bits of the design never match a known bit.
    function automatic bit differs(input [W-1:0] r, input [W-1:0] d, input [W-1:0] care);
        differs = !(((d | ~care) ==? (r | ~care)) === 1'b1);
    endfunction

    task automatic check;
        reg [W-1:0] rv, dv;
        begin
            rv = {data_ref, count_ref, compare_ref, status_ref, cause_ref, epc_ref, config_ref, prid_ref, timer_ref};
            dv = {data_dut, count_dut, compare_dut, status_dut, cause_dut, epc_dut, config_dut, prid_dut, timer_dut};
            samples = samples + 1;
            if (differs(rv, dv, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10) begin
                    $display("MISMATCH t=%0t rst=%b we=%b wa=%0d ra=%0d di=%h ex=%h cur=%h ds=%b", $time, rst, we_i, waddr_i,
                             raddr_i, data_i, excepttype_i, current_inst_addr_i, is_in_delayslot_i);
                    $display("   ref: data=%h cnt=%h cmp=%h st=%h cause=%h epc=%h cfg=%h prid=%h tint=%b", data_ref, count_ref,
                             compare_ref, status_ref, cause_ref, epc_ref, config_ref, prid_ref, timer_ref);
                    $display("   dut: data=%h cnt=%h cmp=%h st=%h cause=%h epc=%h cfg=%h prid=%h tint=%b", data_dut, count_dut,
                             compare_dut, status_dut, cause_dut, epc_dut, config_dut, prid_dut, timer_dut);
                end
            end
        end
    endtask

    initial begin
        #40 check;                       // just before the first posedge
        forever begin
            #30 check;                   // posedge + 20
            #50 check;                   // negedge + 20
            #20 check;                   // next posedge - 10
        end
    end

    // ---------------- stimulus helpers (inputs change 10 after posedge) ----------------
    task automatic tick;
        begin
            @(posedge clk);
            #10;
        end
    endtask

    localparam [4:0] A_COUNT = 5'd9, A_COMPARE = 5'd11, A_STATUS = 5'd12, A_CAUSE = 5'd13,
                     A_EPC = 5'd14, A_PRID = 5'd15, A_CONFIG = 5'd16;

    function automatic [4:0] rd_addr(input integer dummy);
        begin
            case ($urandom % 7)
                0: rd_addr = A_COUNT;
                1: rd_addr = A_COMPARE;
                2: rd_addr = A_STATUS;
                3: rd_addr = A_CAUSE;
                4: rd_addr = A_EPC;
                5: rd_addr = A_PRID;
                default: rd_addr = A_CONFIG;
            endcase
        end
    endfunction

    // one idle cycle: no write, no exception, garbage on the write-side data buses
    task automatic idle1;
        begin
            tick;
            we_i = 0; excepttype_i = 0;
            waddr_i = $urandom; data_i = $urandom;
            current_inst_addr_i = $urandom; is_in_delayslot_i = $urandom;
            raddr_i = rd_addr(0);
        end
    endtask

    task automatic idle(input integer n);
        integer k;
        begin
            for (k = 0; k < n; k = k + 1) idle1;
        end
    endtask

    // one write cycle (never together with an exception, never to CAUSE)
    task automatic wr(input [4:0] wa, input [31:0] d);
        begin
            tick;
            we_i = 1; waddr_i = wa; data_i = d; excepttype_i = 0;
            current_inst_addr_i = $urandom; is_in_delayslot_i = $urandom;
            raddr_i = rd_addr(0);
        end
    endtask

    // one exception / ERET cycle (never together with a register write)
    task automatic exc(input [31:0] ex, input [31:0] cur, input ds);
        begin
            tick;
            we_i = 0; waddr_i = $urandom; data_i = $urandom;
            excepttype_i = ex; current_inst_addr_i = cur; is_in_delayslot_i = ds;
            raddr_i = rd_addr(0);
        end
    endtask

    // random write to one of COUNT / COMPARE / STATUS / EPC
    function automatic [31:0] rnd32(input integer dummy);
        begin
            case ($urandom % 6)
                0: rnd32 = 32'd0;
                1: rnd32 = 32'hFFFFFFFF;
                2: rnd32 = $urandom % 64;
                3: rnd32 = 32'd0 - ($urandom % 64);
                default: rnd32 = $urandom;
            endcase
        end
    endfunction

    function automatic [31:0] rnd_exc(input integer dummy);
        begin
            case ($urandom % 16)
                0, 1, 2:    rnd_exc = 32'h00000001;
                3, 4:       rnd_exc = 32'h00000008;
                5, 6:       rnd_exc = 32'h0000000a;
                7, 8:       rnd_exc = 32'h0000000c;
                9, 10:      rnd_exc = 32'h0000000d;
                11, 12, 13: rnd_exc = 32'h0000000e;
                default: begin
                    case ($urandom % 8)
                        0: rnd_exc = 32'h00000002;
                        1: rnd_exc = 32'h00000003;
                        2: rnd_exc = 32'h00000009;
                        3: rnd_exc = 32'h0000000f;
                        4: rnd_exc = 32'h00000010;
                        5: rnd_exc = 32'h00000101;
                        6: rnd_exc = 32'h80000008;
                        default: rnd_exc = 32'h0000000b;
                    endcase
                end
            endcase
        end
    endfunction

    function automatic [31:0] rnd_pc(input integer dummy);
        begin
            case ($urandom % 5)
                0: rnd_pc = $urandom % 8;                 // small: PC-4 wraps
                1: rnd_pc = 32'd0 - ($urandom % 8);
                default: rnd_pc = $urandom;
            endcase
        end
    endfunction

    // ---------------- main sequence ----------------
    integer i;
    reg [31:0] c0;
    initial begin
        // start-up reset (garbage on the other inputs in the first reset cycles: reset has priority)
        rst = 1; we_i = 1; waddr_i = A_STATUS; raddr_i = A_COUNT; data_i = 32'hA5A5A5A5; excepttype_i = 32'h1; int_i = 0;
        current_inst_addr_i = 32'h00001000; is_in_delayslot_i = 1;
        tick;
        we_i = 1; waddr_i = A_EPC; raddr_i = A_STATUS; data_i = 32'h5A5A5A5A; excepttype_i = 32'h1;
        tick;
        we_i = 0; waddr_i = 0; raddr_i = 5'd0; data_i = 0; excepttype_i = 0; current_inst_addr_i = 0; is_in_delayslot_i = 0;
        tick;
        rst = 0;                         // released; address 0 (unlisted) is read right after reset
        idle1; raddr_i = 5'd0;
        idle1; raddr_i = 5'd0;
        idle1; raddr_i = 5'd0;

        // read every register once and watch COUNT advance
        for (i = 0; i < 14; i = i + 1) begin
            idle1;
            raddr_i = (i % 7 == 0) ? A_COUNT : (i % 7 == 1) ? A_COMPARE : (i % 7 == 2) ? A_STATUS : (i % 7 == 3) ? A_CAUSE :
                      (i % 7 == 4) ? A_EPC : (i % 7 == 5) ? A_PRID : A_CONFIG;
        end

        // plain register writes
        wr(A_EPC, 32'hDEADBEEF);      idle(2);
        wr(A_STATUS, 32'h1000FF01);   idle(2);          // EXL = 0
        wr(A_STATUS, 32'hFFFFFFFD);   idle(2);          // EXL = 0, everything else set
        wr(A_STATUS, 32'h10000000);   idle(1);

        // each exception with EXL = 0, normal and delay-slot, then ERET
        exc(32'h8, 32'h00000100, 0);  idle(2);
        exc(32'he, 32'h0, 0);         idle(2);
        exc(32'h8, 32'h00000200, 1);  idle(2);
        exc(32'he, 32'h0, 0);         idle(1);
        exc(32'ha, 32'h00000300, 0);  idle(2);
        exc(32'he, 32'h0, 0);         idle(1);
        exc(32'ha, 32'h00000400, 1);  idle(2);
        exc(32'he, 32'h0, 0);         idle(1);
        exc(32'hc, 32'h00000500, 0);  idle(2);
        exc(32'he, 32'h0, 0);         idle(1);
        exc(32'hc, 32'h00000600, 1);  idle(2);
        exc(32'he, 32'h0, 0);         idle(1);
        exc(32'hd, 32'h00000700, 0);  idle(2);
        exc(32'he, 32'h0, 0);         idle(1);
        exc(32'hd, 32'h00000800, 1);  idle(2);
        exc(32'he, 32'h0, 0);         idle(1);
        exc(32'h1, 32'h00000900, 0);  idle(2);
        exc(32'he, 32'h0, 0);         idle(1);
        exc(32'h1, 32'h00000A00, 1);  idle(2);
        exc(32'he, 32'h0, 0);         idle(1);
        // exceptions while EXL = 1: epc / BD frozen except for the interrupt (0x1)
        exc(32'h8, 32'h00000B00, 0);  idle(1);
        exc(32'h8, 32'h00000C00, 1);  idle(1);
        exc(32'ha, 32'h00000D00, 0);  idle(1);
        exc(32'hc, 32'h00000E00, 1);  idle(1);
        exc(32'hd, 32'h00000F00, 0);  idle(1);
        exc(32'h1, 32'h00001100, 1);  idle(1);
        exc(32'h1, 32'h00001200, 0);  idle(1);
        exc(32'h8, 32'h00001300, 1);  idle(1);
        exc(32'he, 32'h0, 0);         idle(1);
        exc(32'he, 32'h0, 1);         idle(1);          // ERET with EXL already 0
        exc(32'h8, 32'h00000002, 1);  idle(1);          // delay slot near address 0: EPC wraps
        exc(32'he, 32'h0, 0);         idle(1);
        // ExcCode changes while EXL stays 1
        exc(32'h8, 32'h20, 0); exc(32'ha, 32'h24, 0); exc(32'hc, 32'h28, 0); exc(32'hd, 32'h2c, 0); exc(32'h1, 32'h30, 0);
        idle(1);
        exc(32'he, 32'h0, 0);         idle(1);
        // exception values that change nothing
        exc(32'h2, 32'h40, 0);  exc(32'h3, 32'h44, 1);  exc(32'h9, 32'h48, 0);  exc(32'h101, 32'h4c, 1);
        exc(32'h80000008, 32'h50, 0);  exc(32'h10, 32'h54, 0);  exc(32'hb, 32'h58, 1);
        idle(2);

        // ---- timer ----
        wr(A_COUNT, 32'd100);         idle(1);
        wr(A_COMPARE, 32'd110);       idle(14);          // fires when COUNT reaches 110, then stays
        wr(A_COMPARE, 32'd5000);      idle(3);           // write de-asserts timer_int
        wr(A_COUNT, 32'd4990);        idle(14);
        wr(A_COUNT, 32'd1);           wr(A_COMPARE, 32'd0);  idle(6);   // compare == 0: never fires
        wr(A_COUNT, 32'hFFFFFFFD);    idle(8);           // COUNT wraps through 0 with COMPARE == 0
        wr(A_COUNT, 32'd0);           wr(A_COMPARE, 32'd1);  idle(4);   // compare == 1 fires when count == 1
        wr(A_COMPARE, 32'd0);         idle(2);
        // COUNT write instead of the increment
        wr(A_COUNT, 32'h12345678);    wr(A_COUNT, 32'h9ABCDEF0);  wr(A_COUNT, 32'h00000000); idle(3);
        // compare written exactly on / one edge before / one edge after the match edge
        for (i = 0; i < 12; i = i + 1) begin
            idle1;
            c0 = count_ref + 32'd2 + 32'd3;               // matches 3 edges after the write edge (the write is applied one tick later)
            wr(A_COMPARE, c0);
            case (i % 4)
                0: begin idle(2); wr(A_COMPARE, 32'd77 + i); end      // written on the match edge: write wins
                1: begin idle(1); wr(A_COMPARE, 32'd90 + i); end      // written one edge before the match
                2: begin idle(3); wr(A_COMPARE, 32'd100 + i); end     // written one edge after the match
                3: begin idle(2); wr(A_COUNT, 32'd7); end             // COUNT written on the match edge
            endcase
            idle(8);
        end
        // compare differing from COUNT only in the top bit / in single bits
        wr(A_COUNT, 32'h80000001);    wr(A_COMPARE, 32'h00000005);  idle(8);
        wr(A_COUNT, 32'h00000001);    wr(A_COMPARE, 32'h80000005);  idle(8);
        wr(A_COUNT, 32'h0FFFFFFD);    wr(A_COMPARE, 32'h10000001);  idle(8);
        wr(A_COMPARE, 32'h00000000);  idle(1);
        wr(A_COUNT, 32'hFFFFFFF0);    wr(A_COMPARE, 32'hFFFFFFF5);  idle(10);   // fire near the wrap
        wr(A_COMPARE, 32'd1);         idle(2);
        wr(A_COUNT, 32'hFFFFFFFE);    idle(6);           // fires after the wrap when count passes 1

        // ---- random ----
        for (i = 0; i < 8000; i = i + 1) begin
            case ($urandom % 100)
                0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29,
                30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44: idle1;
                45, 46, 47, 48, 49, 50, 51: begin
                    case ($urandom % 3)
                        0: wr(A_COUNT, rnd32(0));
                        1: wr(A_COUNT, compare_ref - ($urandom % 6));
                        default: wr(A_COUNT, 32'd0 - ($urandom % 10));
                    endcase
                end
                52, 53, 54, 55, 56, 57, 58, 59, 60: begin
                    case ($urandom % 4)
                        0: wr(A_COMPARE, rnd32(0));
                        1, 2: wr(A_COMPARE, count_ref + 32'd2 + ($urandom % 8));
                        default: wr(A_COMPARE, count_ref);
                    endcase
                end
                61, 62, 63, 64, 65, 66: wr(A_STATUS, rnd32(0));
                67, 68, 69, 70: wr(A_EPC, rnd32(0));
                default: exc(rnd_exc(0), rnd_pc(0), $urandom);
            endcase
        end

        idle(4);
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    // watchdog (never reached in a normal run)
    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
