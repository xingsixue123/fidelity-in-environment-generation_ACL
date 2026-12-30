`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst;
    logic [5:0] stall;
    logic flush;
    logic [31:0] new_pc;
    logic branch_flag_i;
    logic [31:0] branch_target_address_i;
    logic [31:0] pc_ref;
    logic [31:0] pc_dut;
    logic ce_ref;
    logic ce_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_pc = 0, errortime_pc = 0;
    int errors_ce = 0, errortime_ce = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i),
        .pc(pc_ref),
        .ce(ce_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .stall(stall),
        .flush(flush),
        .new_pc(new_pc),
        .branch_flag_i(branch_flag_i),
        .branch_target_address_i(branch_target_address_i),
        .pc(pc_dut),
        .ce(ce_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((pc_ref ^ pc_dut ^ pc_ref) === pc_ref)) begin
                if (errors_pc == 0) errortime_pc = $time;
                errors_pc++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output pc: expected %h, got %h", $time, pc_ref, pc_dut);
            end

            if ((1'b1) && !((ce_ref ^ ce_dut ^ ce_ref) === ce_ref)) begin
                if (errors_ce == 0) errortime_ce = $time;
                errors_ce++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output ce: expected %h, got %h", $time, ce_ref, ce_dut);
            end

            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
                shown++;
            end
        end
    endtask

    // protocol / transaction level failures detected by the stimulus process
    task automatic aux_fail(input string msg);
        if (aux_errors == 0) aux_errortime = $time;
        aux_errors++;
        errors++;
        samples++;
        if (shown < 12) $display("Mismatch at time %0t: %s", $time, msg);
        shown++;
    endtask

    initial begin
        #4;
        forever begin
            do_check();
            #5;
        end
    end

    // ---- stimulus ----
    initial begin
        rst = 1; stall = 0; flush = 0; new_pc = 0; branch_flag_i = 0; branch_target_address_i = 0;
        check_en = 1'b1;
        repeat (3) @(negedge clk);
        for (int i = 0; i < 3000; i++) begin
            if (i % 600 == 300) begin
                // reset in the middle of operation (1..3 cycles), other inputs keep toggling
                rst = 1;
            end else if (rst && $urandom_range(0, 1)) rst = 0;
            else if (!rst && $urandom_range(0, 399) == 0) rst = 1;
            stall = $urandom;
            if ($urandom_range(0, 3) != 0) stall[0] = 1'b0;
            flush = ($urandom_range(0, 11) == 0);
            new_pc = $urandom;
            branch_flag_i = ($urandom_range(0, 3) == 0);
            branch_target_address_i = $urandom;
            if (i < 40) begin flush = 0; branch_flag_i = 0; stall = 0; end   // let the pc count first
            @(negedge clk);
        end
        $finish;
    end

    final begin
        if (errors_pc) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "pc", errors_pc, errortime_pc);
        else $display("Hint: Output '%s' has no mismatches.", "pc");
        if (errors_ce) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ce", errors_ce, errortime_ce);
        else $display("Hint: Output '%s' has no mismatches.", "ce");
        if (aux_errors) $display("Hint: %0d protocol/transaction check failures. First at time %0d.", aux_errors, aux_errortime);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
