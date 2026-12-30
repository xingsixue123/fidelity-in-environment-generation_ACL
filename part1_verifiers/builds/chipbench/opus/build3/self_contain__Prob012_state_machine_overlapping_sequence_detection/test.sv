`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst;
    logic data;
    logic flag_ref;
    logic flag_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_flag = 0, errortime_flag = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    function automatic int jit();
        int k;
        k = $urandom_range(0, 5);
        jit = (k < 3) ? k + 1 : k + 3;   // 1,2,3,6,7,8
    endfunction

    task automatic rst_pulse(input int cycles);
        #(jit()) rst = 1'b0;
        repeat (cycles) @(negedge clk);
        #(jit()) rst = 1'b1;
    endtask

    localparam [3:0] P1 = 4'b1011;
    localparam [7:0] P2 = 8'b10110111;
    localparam [6:0] P3 = 7'b1011011;

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((rst === 1'b1) && !((flag_ref ^ flag_dut ^ flag_ref) === flag_ref)) begin
                if (errors_flag == 0) errortime_flag = $time;
                errors_flag++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output flag: expected %h, got %h", $time, flag_ref, flag_dut);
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

    // a passed transaction level check counts as one sample
    task automatic aux_pass();
        samples++;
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
        rst = 0; data = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        #(jit()) rst = 1;
        for (int i = 0; i < 600; i++) begin
            int k;
            k = $urandom_range(0, 9);
            if (k < 3) begin
                for (int b = 3; b >= 0; b--) begin @(negedge clk); data = P1[b]; end
            end else if (k < 5) begin
                for (int b = 7; b >= 0; b--) begin @(negedge clk); data = P2[b]; end
            end else if (k < 6) begin
                for (int b = 6; b >= 0; b--) begin @(negedge clk); data = P3[b]; end
            end else begin
                repeat ($urandom_range(1, 8)) begin @(negedge clk); data = $urandom; end
            end
            if (i % 150 == 75) begin @(negedge clk); data = $urandom; rst_pulse($urandom_range(2, 3)); end
        end
        repeat (4) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_flag) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", errors_flag, errortime_flag);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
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
