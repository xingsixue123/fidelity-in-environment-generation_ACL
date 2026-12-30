`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  [7:0] a;
    reg  [7:0] b;
    reg  [7:0] c;
    wire [7:0] d_ref;
    wire [7:0] d_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_d = 0, errt_d = 0;
    reg en_d = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_d && (d_ref !== (d_ref ^ d_dut ^ d_ref))) begin
                    if (err_d == 0) errt_d = $time;
                    err_d = err_d + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i;
    task rnd_in;
        begin
            case ({$random} % 4)
                0: begin a <= $random; b <= a; c <= $random; end
                1: begin a <= {$random} % 4; b <= {$random} % 4; c <= {$random} % 4; end
                2: begin a <= 8'hFF; b <= $random; c <= 8'hFF; end
                default: begin a <= $random; b <= $random; c <= $random; end
            endcase
        end
    endtask
    initial begin
        rst_n = 1'b0; a = 8'd50; b = 8'd60; c = 8'd70;
        @(posedge clk); started = 1'b1;
        @(posedge clk) begin a <= 8'd9; b <= 8'd8; c <= 8'd7; end   // non-zero inputs during reset
        @(posedge clk); #3 rst_n = 1'b1;                              // release between edges
        for (i = 0; i < 400; i = i + 1) begin @(posedge clk); rnd_in(); end
        // asynchronous reset asserted between edges, inputs keep changing
        for (i = 0; i < 12; i = i + 1) begin
            repeat (5 + {$random} % 20) begin @(posedge clk); rnd_in(); end
            #3 rst_n = 1'b0;
            repeat (1 + {$random} % 3) begin @(posedge clk); rnd_in(); end
            #3 rst_n = 1'b1;
        end
        for (i = 0; i < 400; i = i + 1) begin @(posedge clk); rnd_in(); end
        @(posedge clk); @(posedge clk);
        #1 $finish;
    end


    final begin
        if (err_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "d", err_d, errt_d);
        else $display("Hint: Output '%s' has no mismatches.", "d");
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
