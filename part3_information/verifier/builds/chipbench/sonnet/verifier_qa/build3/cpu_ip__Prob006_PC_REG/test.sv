`timescale 1ns/1ps

// Reset is applied only at start-up (rst high for the first edges, released 1 ns after a rising edge).
// While ce is 0 (up to and including the first edge after release) flush and branch_flag_i stay low.
// The reference pc is X until the clear, X reference bits match anything.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg         rst;
    reg  [5:0]  stall;
    reg         flush;
    reg  [31:0] new_pc;
    reg         branch_flag_i;
    reg  [31:0] branch_target_address_i;
    wire [31:0] pc_ref, pc_dut;
    wire        ce_ref, ce_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
                     .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
                     .pc(pc_ref), .ce(ce_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
                     .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
                     .pc(pc_dut), .ce(ce_dut));

    integer errors = 0, samples = 0, err_pc = 0, err_ce = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(pc_ref, pc_dut, 32)) begin e = 1; err_pc++; end
        if (bad_bits(ce_ref, ce_dut, 1))  begin e = 1; err_ce++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // ---------------- stimulus ----------------
    task automatic cyc(input int n);
        repeat (n) begin @(posedge clk); #1; end
    endtask

    task automatic drive(input [5:0] st, input fl, input [31:0] npc, input br, input [31:0] tgt);
        begin stall = st; flush = fl; new_pc = npc; branch_flag_i = br; branch_target_address_i = tgt; end
    endtask

    integer seed, k;
    reg [31:0] r1, r2, r3;
    initial begin
        seed = 32'h0c0ffee;
        rst = 1'b1;
        drive(6'b0, 1'b0, 32'h0, 1'b0, 32'h0);
        // start-up reset: 3 rising edges (5, 15, 25), released 1 ns after the third edge (edge at 35 is the first one after release)
        @(posedge clk); #1; @(posedge clk); #1; @(posedge clk); #1;
        rst = 1'b0;
        // first edge after release: pc must still be 0, ce goes 1; flush/branch low; stall values and
        // targets are already random (they must not matter while ce is 0)
        drive(6'b000000, 1'b0, 32'hAAAA0000, 1'b0, 32'hBBBB0000);
        cyc(1);
        // plain counting
        drive(6'b000000, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(6);
        // stall holds
        drive(6'b000001, 1'b0, 32'h0, 1'b0, 32'h0); cyc(4);
        // stall bits other than bit 0 do not hold
        drive(6'b111110, 1'b0, 32'h0, 1'b0, 32'h0); cyc(3);
        // branch
        drive(6'b000000, 1'b0, 32'h0, 1'b1, 32'h0000_1000); cyc(1);
        drive(6'b000000, 1'b0, 32'h0, 1'b0, 32'h0000_2000); cyc(3);
        // branch blocked by stall[0]
        drive(6'b000001, 1'b0, 32'h0, 1'b1, 32'h0000_3000); cyc(3);
        drive(6'b000000, 1'b0, 32'h0, 1'b0, 32'h0); cyc(2);
        // flush
        drive(6'b000000, 1'b1, 32'h0000_0020, 1'b0, 32'h0); cyc(1);
        drive(6'b000000, 1'b0, 32'h0, 1'b0, 32'h0); cyc(3);
        // flush during stall
        drive(6'b000001, 1'b1, 32'h0000_0040, 1'b0, 32'h0); cyc(1);
        drive(6'b000001, 1'b0, 32'h0, 1'b0, 32'h0); cyc(3);
        // flush and branch together: flush wins
        drive(6'b000000, 1'b1, 32'h0000_0060, 1'b1, 32'h0000_7000); cyc(1);
        drive(6'b000001, 1'b1, 32'h0000_0080, 1'b1, 32'h0000_7000); cyc(1);
        drive(6'b000000, 1'b0, 32'h0, 1'b0, 32'h0); cyc(2);
        // wrap-around of the +4
        drive(6'b000000, 1'b1, 32'hFFFF_FFF8, 1'b0, 32'h0); cyc(1);
        drive(6'b000000, 1'b0, 32'h0, 1'b0, 32'h0); cyc(4);
        drive(6'b000000, 1'b0, 32'h0, 1'b1, 32'hFFFF_FFFC); cyc(1);
        drive(6'b000000, 1'b0, 32'h0, 1'b0, 32'h0); cyc(3);
        // random traffic with all combinations of flush / stall[0] / branch
        for (k = 0; k < 6000; k = k + 1) begin
            r1 = $random(seed); r2 = $random(seed); r3 = $random(seed);
            case (r3[3:0])
                0, 1, 2, 3, 4, 5: drive(r3[9:4], 1'b0, r1, 1'b0, r2);               // mostly plain / stall
                6, 7, 8, 9:       drive(r3[9:4], 1'b0, r1, 1'b1, r2);               // branch (maybe stalled)
                10, 11:           drive(r3[9:4], 1'b1, r1, 1'b0, r2);               // flush
                12, 13, 14:       drive(r3[9:4], 1'b1, r1, 1'b1, r2);               // flush + branch
                default:          drive(6'b0, r3[10], r1, r3[11], r2);
            endcase
            cyc(1);
        end
        drive(6'b0, 1'b0, 32'h0, 1'b0, 32'h0);
        cyc(8);
        $finish;
    end

    final begin
        if (err_pc) $display("Hint: Output 'pc' has %0d mismatching samples.", err_pc); else $display("Hint: Output 'pc' has no mismatches.");
        if (err_ce) $display("Hint: Output 'ce' has %0d mismatching samples.", err_ce); else $display("Hint: Output 'ce' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
