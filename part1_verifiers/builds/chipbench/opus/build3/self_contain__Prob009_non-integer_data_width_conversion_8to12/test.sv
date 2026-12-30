`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic valid_in;
    logic [7:0] data_in;
    logic valid_out_ref;
    logic valid_out_dut;
    logic [11:0] data_out_ref;
    logic [11:0] data_out_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_valid_out = 0, errortime_valid_out = 0;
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
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_ref),
        .data_out(data_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_dut),
        .data_out(data_out_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((valid_out_ref ^ valid_out_dut ^ valid_out_ref) === valid_out_ref)) begin
                if (errors_valid_out == 0) errortime_valid_out = $time;
                errors_valid_out++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output valid_out: expected %h, got %h", $time, valid_out_ref, valid_out_dut);
            end

            if ((1'b1) && !((data_out_ref ^ data_out_dut ^ data_out_ref) === data_out_ref)) begin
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
        rst_n = 0; valid_in = 0; data_in = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        valid_in = 1; data_in = 8'ha5;   // ignored during reset
        #(jit()) rst_n = 1;
        for (int i = 0; i < 3000; i++) begin
            @(negedge clk);
            case ((i / 200) % 3)
                0: valid_in = 1'b1;
                1: valid_in = ($urandom_range(0, 3) != 0);
                default: valid_in = ($urandom_range(0, 2) == 0);
            endcase
            data_in = $urandom;
            if (i % 500 == 307) begin valid_in = 1; rst_pulse($urandom_range(1, 3)); end
        end
        repeat (3) @(negedge clk);
        $finish;
    end

    final begin
        if (errors_valid_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_out", errors_valid_out, errortime_valid_out);
        else $display("Hint: Output '%s' has no mismatches.", "valid_out");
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
