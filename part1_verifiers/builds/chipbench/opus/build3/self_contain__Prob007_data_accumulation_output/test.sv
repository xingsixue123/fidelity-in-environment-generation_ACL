`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic [7:0] data_in;
    logic valid_a;
    logic ready_b;
    logic ready_a_ref;
    logic ready_a_dut;
    logic valid_b_ref;
    logic valid_b_dut;
    logic [9:0] data_out_ref;
    logic [9:0] data_out_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_ready_a = 0, errortime_ready_a = 0;
    int errors_valid_b = 0, errortime_valid_b = 0;
    int errors_data_out = 0, errortime_data_out = 0;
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
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_out(data_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_out(data_out_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((rst_n === 1'b1) && !((ready_a_ref ^ ready_a_dut ^ ready_a_ref) === ready_a_ref)) begin
                if (errors_ready_a == 0) errortime_ready_a = $time;
                errors_ready_a++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output ready_a: expected %h, got %h", $time, ready_a_ref, ready_a_dut);
            end

            if ((rst_n === 1'b1) && !((valid_b_ref ^ valid_b_dut ^ valid_b_ref) === valid_b_ref)) begin
                if (errors_valid_b == 0) errortime_valid_b = $time;
                errors_valid_b++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output valid_b: expected %h, got %h", $time, valid_b_ref, valid_b_dut);
            end

            if ((rst_n === 1'b1) && !((data_out_ref ^ data_out_dut ^ data_out_ref) === data_out_ref)) begin
                if (errors_data_out == 0) errortime_data_out = $time;
                errors_data_out++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output data_out: expected %h, got %h", $time, data_out_ref, data_out_dut);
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
        rst_n = 0; data_in = 0; valid_a = 0; ready_b = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        #(jit()) rst_n = 1;
        for (int i = 0; i < 4000; i++) begin
            @(negedge clk);
            case ((i / 250) % 4)
                0: begin valid_a = 1'b1; ready_b = 1'b1; end                       // full speed
                1: begin valid_a = $urandom; ready_b = ($urandom_range(0, 3) != 0); end
                2: begin valid_a = ($urandom_range(0, 3) != 0); ready_b = ($urandom_range(0, 3) == 0); end
                default: begin valid_a = 1'b1; ready_b = $urandom; end
            endcase
            data_in = ($urandom_range(0, 4) == 0) ? 8'hff : $urandom;
            if (i % 700 == 333) rst_pulse($urandom_range(2, 3));
        end
        repeat (3) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", errors_ready_a, errortime_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (errors_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", errors_valid_b, errortime_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (errors_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", errors_data_out, errortime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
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
