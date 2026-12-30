`timescale 1 ps/1 ps

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic rst_n;
    logic [1:0] wave_choice;
    logic [4:0] wave_ref;
    logic [4:0] wave_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_wave = 0, errortime_wave = 0;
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
        .wave_choice(wave_choice),
        .wave(wave_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .wave_choice(wave_choice),
        .wave(wave_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((wave_ref ^ wave_dut ^ wave_ref) === wave_ref)) begin
                if (errors_wave == 0) errortime_wave = $time;
                errors_wave++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output wave: expected %h, got %h", $time, wave_ref, wave_dut);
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
        rst_n = 0; wave_choice = 0;
        check_en = 1'b1;
        repeat (2) @(negedge clk);
        #(jit()) rst_n = 1;
        // each waveform long enough for several periods
        for (int c = 0; c < 3; c++) begin
            wave_choice = c[1:0];
            repeat (90) @(negedge clk);
        end
        for (int i = 0; i < 160; i++) begin
            int k;
            k = $urandom_range(0, 9);
            wave_choice = $urandom_range(0, 2);
            repeat ((k < 3) ? $urandom_range(1, 4) : $urandom_range(5, 70)) @(negedge clk);
            if (i % 40 == 20) begin
                wave_choice = $urandom_range(0, 2);
                rst_pulse($urandom_range(1, 3));
                @(negedge clk);
            end
        end
        $finish;
    end

    final begin
        if (errors_wave) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wave", errors_wave, errortime_wave);
        else $display("Hint: Output '%s' has no mismatches.", "wave");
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
