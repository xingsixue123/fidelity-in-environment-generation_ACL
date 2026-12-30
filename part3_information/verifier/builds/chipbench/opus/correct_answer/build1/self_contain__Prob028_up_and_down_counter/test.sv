`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  mode;
    wire [3:0] number_ref;
    wire [3:0] number_dut;
    wire zero_ref;
    wire zero_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_number = 0, errt_number = 0;
    reg en_number = 1'b1;     // per-output compare enable
    integer err_zero = 0, errt_zero = 0;
    reg en_zero = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_ref), .zero(zero_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .mode(mode), .number(number_dut), .zero(zero_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_number && (number_ref !== (number_ref ^ number_dut ^ number_ref))) begin
                    if (err_number == 0) errt_number = $time;
                    err_number = err_number + 1; bad = 1'b1;
                end
                if (en_zero && (zero_ref !== (zero_ref ^ zero_dut ^ zero_ref))) begin
                    if (err_zero == 0) errt_zero = $time;
                    err_zero = err_zero + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, run;
    initial begin
        rst_n = 1'b0; mode = 1'b1;
        @(posedge clk); started = 1'b1;
        @(posedge clk); #3 rst_n = 1'b1;
        for (i = 0; i < 600; i = i + 1) begin
            mode <= $random;
            run = (({$random} % 3) == 0) ? 1 : 1 + {$random} % 25;
            repeat (run) @(posedge clk);
            if (({$random} % 40) == 0) begin
                #3 rst_n = 1'b0;
                if ($random & 1) begin @(posedge clk); @(posedge clk); #3 rst_n = 1'b1; end
                else begin #2 rst_n = 1'b1; end
            end
        end
        @(posedge clk);
        #1 $finish;
    end


    final begin
        if (err_number) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "number", err_number, errt_number);
        else $display("Hint: Output '%s' has no mismatches.", "number");
        if (err_zero) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "zero", err_zero, errt_zero);
        else $display("Hint: Output '%s' has no mismatches.", "zero");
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
