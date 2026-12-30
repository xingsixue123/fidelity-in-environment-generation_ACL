`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic valid_a;
    logic data_a;
    logic ready_a_ref;
    logic ready_a_dut;
    logic valid_b_ref;
    logic valid_b_dut;
    logic [5:0] data_b_ref;
    logic [5:0] data_b_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_ready_a = 0, errortime_ready_a = 0;
    int errors_valid_b = 0, errortime_valid_b = 0;
    int errors_data_b = 0, errortime_data_b = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    function automatic int jit();
        int k;
        k = $urandom_range(0, 5);
        jit = (k < 3) ? k + 1 : k + 3;   // 1,2,3,6,7,8
    endfunction

    task automatic rst_pulse(input int cycles);
        #(jit()) rst_n = 1'b0;
        repeat (cycles) @(negedge clk);
        #(jit()) rst_n = 1'b1;
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_b(data_b_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_b(data_b_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((ready_a_ref ^ ready_a_dut ^ ready_a_ref) === ready_a_ref)) begin
                if (errors_ready_a == 0) errortime_ready_a = $time;
                errors_ready_a++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output ready_a: expected %h, got %h", $time, ready_a_ref, ready_a_dut);
            end

            if ((1'b1) && !((valid_b_ref ^ valid_b_dut ^ valid_b_ref) === valid_b_ref)) begin
                if (errors_valid_b == 0) errortime_valid_b = $time;
                errors_valid_b++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output valid_b: expected %h, got %h", $time, valid_b_ref, valid_b_dut);
            end

            if ((1'b1) && !((data_b_ref ^ data_b_dut ^ data_b_ref) === data_b_ref)) begin
                if (errors_data_b == 0) errortime_data_b = $time;
                errors_data_b++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output data_b: expected %h, got %h", $time, data_b_ref, data_b_dut);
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
        rst_n = 0; valid_a = 0; data_a = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        valid_a = 1; data_a = 1;       // presented while ready_a is 0: must not be received
        #(jit()) rst_n = 1;
        for (int i = 0; i < 3000; i++) begin
            @(negedge clk);
            case ((i / 300) % 3)
                0: valid_a = 1'b1;                          // back-to-back words
                1: valid_a = ($urandom_range(0, 3) != 0);
                default: valid_a = ($urandom_range(0, 2) == 0);
            endcase
            data_a = $urandom;
            if (i % 400 == 211) rst_pulse($urandom_range(1, 3));
        end
        repeat (3) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", errors_ready_a, errortime_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (errors_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", errors_valid_b, errortime_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (errors_data_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_b", errors_data_b, errortime_data_b);
        else $display("Hint: Output '%s' has no mismatches.", "data_b");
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
