`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  pass_request;
    wire [7:0] clock_ref;
    wire [7:0] clock_dut;
    wire red_ref;
    wire red_dut;
    wire yellow_ref;
    wire yellow_dut;
    wire green_ref;
    wire green_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_clock = 0, errt_clock = 0;
    reg en_clock = 1'b1;     // per-output compare enable
    integer err_red = 0, errt_red = 0;
    reg en_red = 1'b1;     // per-output compare enable
    integer err_yellow = 0, errt_yellow = 0;
    reg en_yellow = 1'b1;     // per-output compare enable
    integer err_green = 0, errt_green = 0;
    reg en_green = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_clock && (clock_ref !== (clock_ref ^ clock_dut ^ clock_ref))) begin
                    if (err_clock == 0) errt_clock = $time;
                    err_clock = err_clock + 1; bad = 1'b1;
                end
                if (en_red && (red_ref !== (red_ref ^ red_dut ^ red_ref))) begin
                    if (err_red == 0) errt_red = $time;
                    err_red = err_red + 1; bad = 1'b1;
                end
                if (en_yellow && (yellow_ref !== (yellow_ref ^ yellow_dut ^ yellow_ref))) begin
                    if (err_yellow == 0) errt_yellow = $time;
                    err_yellow = err_yellow + 1; bad = 1'b1;
                end
                if (en_green && (green_ref !== (green_ref ^ green_dut ^ green_ref))) begin
                    if (err_green == 0) errt_green = $time;
                    err_green = err_green + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i, dens;
    initial begin
        rst_n = 1'b0; pass_request = 1'b0;
        @(posedge clk); started = 1'b1;
        @(posedge clk); #3 rst_n = 1'b1;
        dens = 0;
        for (i = 0; i < 9000; i = i + 1) begin
            if ((i % 600) == 0) dens = ((i / 600) % 4 == 0) ? 0 : ((i / 600) % 4 == 1) ? 100 : 2 + {$random} % 10;
            @(posedge clk);
            pass_request <= ({$random} % 100) < dens;
            if (({$random} % 1500) == 0) begin
                #3 rst_n = 1'b0;
                if ($random & 1) begin @(posedge clk); @(posedge clk); #3 rst_n = 1'b1; end
                else begin #2 rst_n = 1'b1; end
            end
        end
        @(posedge clk);
        #1 $finish;
    end


    final begin
        if (err_clock) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "clock", err_clock, errt_clock);
        else $display("Hint: Output '%s' has no mismatches.", "clock");
        if (err_red) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "red", err_red, errt_red);
        else $display("Hint: Output '%s' has no mismatches.", "red");
        if (err_yellow) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "yellow", err_yellow, errt_yellow);
        else $display("Hint: Output '%s' has no mismatches.", "yellow");
        if (err_green) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "green", err_green, errt_green);
        else $display("Hint: Output '%s' has no mismatches.", "green");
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
