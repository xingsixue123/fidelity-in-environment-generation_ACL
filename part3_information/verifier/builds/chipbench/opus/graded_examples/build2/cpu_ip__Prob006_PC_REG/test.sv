`timescale 1 ps/1 ps

// PC register. Synchronous design (no asynchronous behaviour is specified):
// all inputs change right after posedges (NBA), outputs compared at every negedge and 1 unit before every posedge.
// Before reset has propagated (ce/pc unknown in the reference) the reference is X,
// i.e. don't care. Stimulus: initial reset, random stall/flush/branch mixes with all
// priority combinations, ~10 mid-run resets of 1..4 cycles.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst, flush, branch_flag_i;
    logic [5:0]  stall;
    logic [31:0] new_pc, branch_target_address_i;
    wire  [31:0] pc_ref, pc_dut;
    wire         ce_ref, ce_dut;

    RefModule good1 (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
        .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
        .pc(pc_ref), .ce(ce_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc),
        .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i),
        .pc(pc_dut), .ce(ce_dut));

    int errors = 0, errortime = 0, samples = 0;
    int e_pc = 0, t_pc = 0, e_ce = 0, t_ce = 0;

    // outputs are sampled at every negedge and 1 time unit before every posedge
    event tb_sample_ev;
    always @(negedge clk) begin -> tb_sample_ev; #4 -> tb_sample_ev; end
    always @(tb_sample_ev) begin
        samples++;
        if ({pc_ref, ce_ref} !== ({pc_ref, ce_ref} ^ {pc_dut, ce_dut} ^ {pc_ref, ce_ref})) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (pc_ref !== (pc_ref ^ pc_dut ^ pc_ref)) begin if (e_pc == 0) t_pc = $time; e_pc++; end
        if (ce_ref !== (ce_ref ^ ce_dut ^ ce_ref)) begin if (e_ce == 0) t_ce = $time; e_ce++; end
    end

    task automatic cyc(input logic r, input logic [5:0] s, input logic f, input logic b);
        @(posedge clk);
        rst <= r; stall <= s; flush <= f; branch_flag_i <= b;
        new_pc <= $urandom; branch_target_address_i <= $urandom;
    endtask

    initial begin
        rst = 1; stall = 0; flush = 0; branch_flag_i = 0; new_pc = 0; branch_target_address_i = 0;
        repeat (3) @(posedge clk);
        // plain counting
        repeat (8) cyc(0, 0, 0, 0);
        // every combination of stall[0]/flush/branch, a few times each
        for (int k = 0; k < 4; k++)
            for (int c = 0; c < 8; c++) begin
                cyc(0, {$urandom} & 6'h3E | c[2], c[1], c[0]);
                cyc(0, 0, 0, 0);
            end
        // other stall bits must not matter
        repeat (10) cyc(0, {$urandom} & 6'h3E, 0, 0);
        repeat (10) cyc(0, {$urandom} & 6'h3E, 0, 1);
        // long stall, then flush during stall, then branch during stall
        repeat (4) cyc(0, 6'h01, 0, 0);
        cyc(0, 6'h3F, 1, 0); cyc(0, 6'h3F, 0, 1); cyc(0, 6'h0F, 1, 1);
        repeat (3) cyc(0, 0, 0, 0);
        // reset with flush / branch active (ce must win), one-cycle reset
        cyc(1, 0, 1, 1); cyc(0, 0, 1, 1); cyc(0, 0, 1, 0); cyc(0, 0, 0, 0);
        cyc(1, 0, 0, 0); cyc(1, 6'h01, 1, 0); cyc(0, 0, 0, 1); repeat (3) cyc(0, 0, 0, 0);
        // random
        for (int n = 0; n < 3000; n++) begin
            logic r;
            r = ($urandom_range(0, 299) == 0);
            if (r) begin
                repeat ($urandom_range(1, 4)) cyc(1, $urandom, $urandom, $urandom);
            end
            else cyc(0, ($urandom_range(0, 99) < 30) ? 6'($urandom) | 6'h01 : 6'($urandom) & 6'h3E,
                        ($urandom_range(0, 99) < 10), ($urandom_range(0, 99) < 25));
        end
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (e_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "pc", e_pc, t_pc);
        else $display("Hint: Output '%s' has no mismatches.", "pc");
        if (e_ce) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ce", e_ce, t_ce);
        else $display("Hint: Output '%s' has no mismatches.", "ce");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
