`timescale 1ns/1ps
// Testbench for the CP0 register file.
// Timeline per cycle (relative to posedge clk): +2 sample A, +3 stimulus update, +7 sample B.
// Reset kind is not stated: rst changes only at stimulus time, is held >=1 edge, and in the cycle where it is
// asserted only data_o (0 while rst is high) is compared at sample B.
// Never applied (unspecified in the prompt): raddr_i outside {9,11,12,13,14,15,16}; a write to STATUS/CAUSE/EPC in the
// same cycle as an exception that touches the same register; a COMPARE write at the edge where count==compare!=0;
// CAUSE writes keep all bits except [9:8],[23:22] (and IP=int_i) at their current value.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg         rst = 1'b0;
    reg         we_i = 1'b0;
    reg  [4:0]  waddr_i = 5'd0;
    reg  [4:0]  raddr_i = 5'd9;
    reg  [31:0] data_i = 32'd0;
    reg  [31:0] excepttype_i = 32'd0;
    reg  [5:0]  int_i = 6'd0;
    reg  [31:0] current_inst_addr_i = 32'd0;
    reg         is_in_delayslot_i = 1'b0;

    wire [31:0] data_o_r, count_o_r, compare_o_r, status_o_r, cause_o_r, epc_o_r, config_o_r, prid_o_r;
    wire [31:0] data_o_d, count_o_d, compare_o_d, status_o_d, cause_o_d, epc_o_d, config_o_d, prid_o_d;
    wire        timer_int_o_r, timer_int_o_d;

    RefModule ref_i (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                     .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
                     .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_r), .count_o(count_o_r),
                     .compare_o(compare_o_r), .status_o(status_o_r), .cause_o(cause_o_r), .epc_o(epc_o_r),
                     .config_o(config_o_r), .prid_o(prid_o_r), .timer_int_o(timer_int_o_r));
    TopModule dut_i (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                     .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
                     .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_d), .count_o(count_o_d),
                     .compare_o(compare_o_d), .status_o(status_o_d), .cause_o(cause_o_d), .epc_o(epc_o_d),
                     .config_o(config_o_d), .prid_o(prid_o_d), .timer_int_o(timer_int_o_d));

    integer errors  = 0;
    integer samples = 0;
    reg     chk_en  = 1'b0;
    reg     maskB   = 1'b0;

    task automatic check(input only_data);
        begin
            if (chk_en) begin
                samples = samples + 1;
                if (only_data) begin
                    if (data_o_r !== data_o_d) begin
                        errors = errors + 1;
                        if (errors <= 10) $display("MISMATCH t=%0t (rst cycle) data_o ref=%h dut=%h", $time, data_o_r, data_o_d);
                    end
                end else if ({data_o_r, count_o_r, compare_o_r, status_o_r, cause_o_r, epc_o_r, config_o_r, prid_o_r, timer_int_o_r} !==
                             {data_o_d, count_o_d, compare_o_d, status_o_d, cause_o_d, epc_o_d, config_o_d, prid_o_d, timer_int_o_d}) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t raddr=%0d\n  ref: data=%h cnt=%h cmp=%h st=%h ca=%h epc=%h cfg=%h prid=%h ti=%b\n  dut: data=%h cnt=%h cmp=%h st=%h ca=%h epc=%h cfg=%h prid=%h ti=%b",
                                 $time, raddr_i,
                                 data_o_r, count_o_r, compare_o_r, status_o_r, cause_o_r, epc_o_r, config_o_r, prid_o_r, timer_int_o_r,
                                 data_o_d, count_o_d, compare_o_d, status_o_d, cause_o_d, epc_o_d, config_o_d, prid_o_d, timer_int_o_d);
                end
            end
        end
    endtask

    always @(posedge clk) begin #2; check(1'b0); end
    always @(negedge clk) begin #2; if (maskB) begin maskB = 1'b0; check(1'b1); end else check(1'b0); end

    // ---------------- deterministic PRNG ----------------
    reg [31:0] seed = 32'h9E3779B9;
    function [31:0] rnd;
        input integer dummy;
        begin
            seed = seed ^ (seed << 13);
            seed = seed ^ (seed >> 17);
            seed = seed ^ (seed << 5);
            rnd  = seed;
        end
    endfunction

    function [4:0] pick_raddr;
        input integer dummy;
        reg [31:0] r;
        begin
            r = rnd(0) % 7;
            case (r)
                0: pick_raddr = 5'd9;
                1: pick_raddr = 5'd11;
                2: pick_raddr = 5'd12;
                3: pick_raddr = 5'd13;
                4: pick_raddr = 5'd14;
                5: pick_raddr = 5'd15;
                default: pick_raddr = 5'd16;
            endcase
        end
    endfunction

    function [31:0] pick_exc;           // one of the listed exception types / ERET
        input integer dummy;
        reg [31:0] r;
        begin
            r = rnd(0) % 16;
            case (r)
                0, 1, 2:    pick_exc = 32'h00000001;
                3, 4:       pick_exc = 32'h00000008;
                5:          pick_exc = 32'h0000000a;
                6:          pick_exc = 32'h0000000c;
                7:          pick_exc = 32'h0000000d;
                default:    pick_exc = 32'h0000000e;
            endcase
        end
    endfunction

    function [31:0] pick_other;         // values for which nothing may change
        input integer dummy;
        reg [31:0] r;
        begin
            r = rnd(0) % 16;
            case (r)
                0: pick_other = 32'h00000002;
                1: pick_other = 32'h00000003;
                2: pick_other = 32'h00000004;
                3: pick_other = 32'h00000005;
                4: pick_other = 32'h00000006;
                5: pick_other = 32'h00000007;
                6: pick_other = 32'h00000009;
                7: pick_other = 32'h0000000b;
                8: pick_other = 32'h0000000f;
                9: pick_other = 32'h00000010;
                10: pick_other = 32'h00000018;
                11: pick_other = 32'h00000100;
                12: pick_other = 32'h80000001;
                13: pick_other = 32'h00010008;
                14: pick_other = 32'h0000010e;
                default: pick_other = 32'hFFFFFFFF;
            endcase
        end
    endfunction

    task automatic tick;
        begin
            @(posedge clk);
            #3;
            raddr_i = pick_raddr(0);
        end
    endtask

    task automatic quiet;               // no write, no exception
        begin
            we_i = 1'b0; excepttype_i = 32'd0;
        end
    endtask

    task automatic wr(input [4:0] a, input [31:0] d);
        begin
            we_i = 1'b1; waddr_i = a; data_i = d;
            tick;
            we_i = 1'b0;
        end
    endtask

    // CAUSE write: bits [9:8] and [23:22] from d, everything else (incl. IP = int_i) unchanged
    task automatic wr_cause(input [31:0] d);
        reg [31:0] v;
        begin
            v = cause_o_r;
            v[15:10] = int_i;
            v[9:8]   = d[9:8];
            v[23:22] = d[23:22];
            wr(5'd13, v);
        end
    endtask

    task automatic exc(input [31:0] t, input dly, input [31:0] addr);
        begin
            excepttype_i = t; is_in_delayslot_i = dly; current_inst_addr_i = addr;
            tick;
            excepttype_i = 32'd0;
        end
    endtask

    task automatic idle(input integer n);
        begin
            repeat (n) tick;
        end
    endtask

    task automatic do_reset(input integer n);   // assert reset for n edges (n>=1)
        begin
            rst = 1'b1; maskB = 1'b1;
            repeat (n) tick;
            rst = 1'b0;
        end
    endtask

    // ---------------- constrained random cycle ----------------
    task automatic rcycle(input integer p_we, input integer p_exc);
        reg [31:0] ex, d, c;
        reg [4:0]  wa;
        reg        we;
        reg        hits;
        integer    sel;
        begin
            if ((rnd(0) % 4) == 0) int_i = rnd(0);
            // exception
            ex = 32'd0;
            if ((rnd(0) % 100) < p_exc)      ex = pick_exc(0);
            else if ((rnd(0) % 100) < 4)     ex = pick_other(0);
            excepttype_i      = ex;
            is_in_delayslot_i = rnd(0) & 1;
            case (rnd(0) % 5)
                0: current_inst_addr_i = rnd(0);
                1: current_inst_addr_i = rnd(0) & 32'h3;
                2: current_inst_addr_i = rnd(0) & 32'hFFFFC;
                3: current_inst_addr_i = 32'hFFFFFFFC + (rnd(0) & 32'h3);
                default: current_inst_addr_i = 32'h80000000 + (rnd(0) & 32'hFFFF);
            endcase
            // write
            we  = ((rnd(0) % 100) < p_we);
            sel = rnd(0) % 100;
            if (sel < 18)      wa = 5'd9;
            else if (sel < 40) wa = 5'd11;
            else if (sel < 55) wa = 5'd12;
            else if (sel < 72) wa = 5'd13;
            else if (sel < 87) wa = 5'd14;
            else begin
                wa = rnd(0) % 32;
                if (wa == 5'd9 || wa == 5'd11 || wa == 5'd12 || wa == 5'd13 || wa == 5'd14) wa = 5'd10;
            end
            hits = (ex == 32'h1 || ex == 32'h8 || ex == 32'ha || ex == 32'hc || ex == 32'hd || ex == 32'he);
            if (hits && we && (wa == 5'd12 || wa == 5'd13 || wa == 5'd14)) begin
                if (rnd(0) & 1) we = 1'b0; else wa = 5'd9;
            end
            if (we && wa == 5'd11 && compare_o_r != 32'd0 && count_o_r == compare_o_r) we = 1'b0;
            d = rnd(0);
            case (wa)
                5'd9: begin
                    case (rnd(0) % 5)
                        0: d = rnd(0) & 32'hFF;
                        1: d = 32'hFFFFFFF0 + (rnd(0) & 32'hF);
                        2: d = compare_o_r;
                        3: d = compare_o_r - 32'd1 - (rnd(0) & 32'h3);
                        default: d = rnd(0);
                    endcase
                end
                5'd11: begin
                    case (rnd(0) % 10)
                        0, 1, 2, 3, 4, 5: d = count_o_r + 32'd2 + (rnd(0) & 32'h7);
                        6: d = 32'd0;
                        7: d = count_o_r + 32'd1;
                        8: d = 32'hFFFFFFFF;
                        default: d = rnd(0);
                    endcase
                end
                5'd13: begin
                    d = cause_o_r;
                    d[15:10] = int_i;
                    d[9:8]   = rnd(0);
                    d[23:22] = rnd(0);
                end
                default: ;
            endcase
            we_i = we; waddr_i = wa; data_i = d;
            tick;
        end
    endtask

    integer i, n, sec;
    reg [31:0] cc;

    initial begin
        // ---------------- power-up reset ----------------
        rst = 1'b1;
        tick;
        chk_en = 1'b1;
        tick;
        rst = 1'b0;
        idle(8);                                  // free running count, reset values on every register

        // ---------------- counter / COUNT write ----------------
        wr(5'd9, 32'h00001000);
        idle(4);
        wr(5'd9, 32'hFFFFFFFD);                   // wrap around
        idle(6);
        wr(5'd9, 32'd0);
        idle(3);
        wr(5'd9, 32'hFFFFFFFF);
        wr(5'd9, 32'hFFFFFFFF);
        idle(3);

        // ---------------- COMPARE / timer interrupt ----------------
        cc = count_o_r;
        wr(5'd11, cc + 32'd8);                    // fires a few cycles later
        idle(14);
        wr(5'd11, count_o_r + 32'd10);            // clears the pending interrupt, fires again later
        idle(16);
        wr(5'd11, count_o_r + 32'd1);             // compare == count right after the write
        idle(6);
        wr(5'd11, count_o_r + 32'd2);
        idle(1);
        wr(5'd11, 32'd0);                         // compare 0: never fires
        idle(3);
        wr(5'd9, 32'hFFFFFFFE);                   // count passes through 0 with compare == 0
        idle(8);
        wr(5'd11, 32'hFFFFFFFF);                  // fires when the count reaches 0xFFFFFFFF
        wr(5'd9, 32'hFFFFFFF8);
        idle(14);
        wr(5'd11, 32'd5);
        wr(5'd9, 32'd0);                          // count writes make count hit compare
        idle(10);
        wr(5'd11, 32'd5);                         // timer cleared by compare write
        wr(5'd9, 32'd4);                          // count == compare - 1 after the write
        idle(6);
        wr(5'd11, count_o_r + 32'd6);
        wr(5'd9, count_o_r + 32'd4);              // write COUNT so that it equals COMPARE exactly after the edge
        idle(6);
        wr(5'd11, count_o_r + 32'd5);
        idle(2);
        wr(5'd9, 32'd1234);                       // COUNT write while COMPARE pending
        idle(8);

        // ---------------- STATUS / EPC / CAUSE writes ----------------
        wr(5'd12, 32'hA5A5A5A5);
        wr(5'd12, 32'h10000000);
        wr(5'd14, 32'hDEADBEEF);
        wr(5'd14, 32'h00000000);
        idle(2);
        wr_cause(32'h00C00300);
        wr_cause(32'h00000000);
        wr_cause(32'h00400100);
        wr_cause(32'h00800200);
        idle(2);
        // writes to unlisted register numbers change nothing
        wr(5'd0, 32'h12345678);
        wr(5'd10, 32'h87654321);
        wr(5'd15, 32'hFFFFFFFF);
        wr(5'd16, 32'hFFFFFFFF);
        wr(5'd31, 32'hFFFFFFFF);
        wr(5'd8, 32'hFFFFFFFF);
        wr(5'd17, 32'hFFFFFFFF);
        idle(2);
        // we_i low: no write
        we_i = 1'b0; waddr_i = 5'd14; data_i = 32'h11111111; idle(2);
        waddr_i = 5'd12; idle(2);
        waddr_i = 5'd9; idle(2);
        waddr_i = 5'd11; idle(2);
        waddr_i = 5'd13; data_i = 32'hFFFFFFFF; idle(2);

        // ---------------- IP field follows int_i ----------------
        for (i = 0; i < 70; i = i + 1) begin
            int_i = i[5:0] ^ (i[5:0] >> 1);
            tick;
        end
        int_i = 6'd0; idle(2);

        // ---------------- exceptions ----------------
        do_reset(2);
        idle(2);
        exc(32'h00000008, 1'b0, 32'h00001000);    // EXL 0 -> epc, BD=0, code 8
        idle(2);
        exc(32'h0000000a, 1'b1, 32'h00002000);    // EXL 1: code changes, epc/BD unchanged
        idle(2);
        exc(32'h0000000c, 1'b0, 32'h00003000);
        exc(32'h0000000d, 1'b1, 32'h00004000);
        exc(32'h00000001, 1'b1, 32'h00003004);    // interrupt always updates epc/BD even while EXL=1 (epc-4, BD=1, code 0)
        idle(1);
        exc(32'h00000001, 1'b0, 32'h00005000);    // BD cleared
        idle(1);
        exc(32'h0000000e, 1'b0, 32'h00006000);    // ERET clears EXL
        idle(2);
        exc(32'h0000000e, 1'b0, 32'h00006000);    // ERET with EXL already 0
        exc(32'h0000000c, 1'b1, 32'h00004008);    // EXL 0: epc-4, BD=1, code 12
        idle(1);
        exc(32'h0000000e, 1'b1, 32'h00004008);
        exc(32'h0000000d, 1'b0, 32'h00007000);    // BD cleared again (EXL was 0)
        exc(32'h0000000e, 1'b0, 32'h0);
        exc(32'h0000000a, 1'b1, 32'h00000002);    // epc wrap: 2 - 4
        exc(32'h0000000e, 1'b0, 32'h0);
        exc(32'h00000008, 1'b1, 32'h00000000);
        exc(32'h0000000e, 1'b0, 32'h0);
        exc(32'h00000001, 1'b0, 32'hFFFFFFFC);
        exc(32'h0000000e, 1'b0, 32'h0);
        // other values change nothing (EXL 0 and EXL 1)
        for (i = 0; i < 16; i = i + 1) exc(pick_other(0), rnd(0) & 1, rnd(0));
        exc(32'h00000008, 1'b0, 32'h00009000);
        for (i = 0; i < 16; i = i + 1) exc(pick_other(0), rnd(0) & 1, rnd(0));
        exc(32'h0000000e, 1'b0, 32'h0);
        // EXL set by STATUS write gates epc/BD but not EXL/ExcCode
        wr(5'd12, 32'h10000002);
        exc(32'h00000008, 1'b1, 32'h0000A000);
        wr(5'd12, 32'h10000000);
        exc(32'h0000000d, 1'b1, 32'h0000A100);
        wr(5'd12, 32'h00000000);
        exc(32'h0000000c, 1'b0, 32'h0000A200);
        wr(5'd12, 32'hFFFFFFFD);                  // EXL 0 with all other bits set
        exc(32'h00000008, 1'b0, 32'h0000A300);
        exc(32'h0000000e, 1'b0, 32'h0);
        wr(5'd12, 32'h10000000);
        // CAUSE writes around exceptions
        wr_cause(32'h00C00300);
        exc(32'h0000000a, 1'b1, 32'h0000B000);
        wr_cause(32'h00000000);
        exc(32'h0000000e, 1'b0, 32'h0);
        idle(3);

        // ---------------- reset in the middle of activity ----------------
        wr(5'd11, count_o_r + 32'd3);
        we_i = 1'b1; waddr_i = 5'd14; data_i = 32'h12345678; excepttype_i = 32'h8; current_inst_addr_i = 32'h100;
        do_reset(1);
        quiet;
        idle(6);
        wr(5'd11, count_o_r + 32'd4);
        idle(5);
        do_reset(3);                              // after the timer interrupt fired
        idle(5);

        // ---------------- constrained random ----------------
        for (sec = 0; sec < 5; sec = sec + 1) begin
            for (n = 0; n < 1400; n = n + 1) begin
                case (sec)
                    0: rcycle(40, 12);
                    1: rcycle(70, 25);
                    2: rcycle(18, 10);
                    3: rcycle(55, 35);
                    default: rcycle(30, 20);
                endcase
                if ((rnd(0) % 140) == 0) begin
                    // reset pulse with random activity applied
                    we_i = rnd(0); waddr_i = rnd(0); data_i = rnd(0); excepttype_i = pick_exc(0);
                    do_reset(1 + (rnd(0) % 3));
                end
            end
        end
        quiet;
        idle(5);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
