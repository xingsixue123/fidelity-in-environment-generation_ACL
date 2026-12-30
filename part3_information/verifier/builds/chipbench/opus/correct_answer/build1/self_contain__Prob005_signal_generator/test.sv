`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  [1:0] wave_choice;
    wire [4:0] wave_ref;
    wire [4:0] wave_dut;
    wire [4:0] wave_alt;

    integer errors = 0;      // number of mismatching samples
    integer errors_main = 0, errors_alt = 0;   // vs. the two accepted readings
    integer samples = 0;     // number of samples compared
    integer err_wave = 0, errt_wave = 0;
    reg en_wave = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
    RefModule #(.ALT(1)) good2 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_alt));   // second accepted reading of the task
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));

    task check;
        reg bad, bad_alt;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_wave && (wave_ref !== (wave_ref ^ wave_dut ^ wave_ref))) begin
                    if (err_wave == 0) errt_wave = $time;
                    err_wave = err_wave + 1; bad = 1'b1;
                end
                bad_alt = 1'b0;
                if (en_wave && (wave_alt !== (wave_alt ^ wave_dut ^ wave_alt))) bad_alt = 1'b1;
                if (bad) errors_main = errors_main + 1;
                if (bad_alt) errors_alt = errors_alt + 1;
                samples = samples + 1;
                errors = (errors_main < errors_alt) ? errors_main : errors_alt;
            end
        end
    endtask


    integer i, dwell, ch;
    // inputs are changed 1 ps after a rising edge (the reference output of that edge is known)
    initial begin
        rst_n = 1'b0; wave_choice = 2'd0;
        @(posedge clk); started = 1'b1;
        @(posedge clk); #3 rst_n = 1'b1;
        // square from reset for a while, then each waveform for long stretches
        repeat (65) @(posedge clk);
        #1 wave_choice = 2'd1; repeat (50) @(posedge clk);
        #1 wave_choice = 2'd2; repeat (70) @(posedge clk);
        #1 wave_choice = 2'd1; repeat (7) @(posedge clk);
        #1 wave_choice = 2'd2; repeat (45) @(posedge clk);
        #1 if (wave_ref != 5'd20 && wave_alt != 5'd20) wave_choice = 2'd0; repeat (45) @(posedge clk);
        #1 wave_choice = 2'd2; repeat (30) @(posedge clk);
        for (i = 0; i < 400; i = i + 1) begin
            #1;
            ch = {$random} % 3;
            if (ch == 0 && (wave_ref == 5'd20 || wave_alt == 5'd20)) ch = 1;   // square from 20 is ambiguous: avoided
            wave_choice = ch;
            dwell = (({$random} % 4) == 0) ? 1 + {$random} % 3 : 5 + {$random} % 45;
            repeat (dwell) begin
                @(posedge clk);
                if (({$random} % 400) == 0) begin
                    // asynchronous reset (long or short pulse between edges)
                    #3 rst_n = 1'b0;
                    if ($random & 1) begin @(posedge clk); @(posedge clk); end
                    #2 rst_n = 1'b1;
                end
            end
        end
        @(posedge clk);
        #1 $finish;
    end


    final begin
        if (err_wave) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "wave", err_wave, errt_wave);
        else $display("Hint: Output '%s' has no mismatches.", "wave");
        $display("Hint: per-output hints refer to reading 1; mismatches vs reading 1: %0d, vs reading 2: %0d (a design must match one reading)", errors_main, errors_alt);
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
