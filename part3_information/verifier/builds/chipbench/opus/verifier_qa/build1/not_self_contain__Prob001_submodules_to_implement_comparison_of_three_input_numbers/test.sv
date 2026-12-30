`timescale 1 ps/1 ps

module tb();

    int errors = 0;
    int errortime = 0;
    int clocks = 0;
    int errors_d = 0;
    int errortime_d = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [7:0] a;
    logic [7:0] b;
    logic [7:0] c;
    logic [7:0] d_ref;
    logic [7:0] d_dut;

    task automatic rnd();
        @(posedge clk) begin
            a <= ($urandom % 4 == 0) ? 8'($urandom % 4) : 8'($urandom);
            b <= ($urandom % 4 == 0) ? 8'($urandom % 4) : 8'($urandom);
            c <= ($urandom % 6 == 0) ? a : 8'($urandom);
        end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_dut) );

    wire tb_match = (d_ref === (d_ref ^ d_dut ^ d_ref));

    always @(posedge clk, negedge clk) begin
        clocks++;
        if (!tb_match) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
        if (!(d_ref === (d_ref ^ d_dut ^ d_ref))) begin
            if (errors_d == 0) errortime_d = $time;
            errors_d++;
        end
    end

    initial begin
        rst_n <= 1'b0; a <= 8'd0; b <= 8'd0; c <= 8'd0;
        repeat (2) @(posedge clk);
        @(posedge clk) begin a <= 8'd50; b <= 8'd60; c <= 8'd70; end
        #2 rst_n = 1'b1;                       // release between edges
        @(posedge clk) begin a <= 8'd9; b <= 8'd3; c <= 8'd200; end
        @(posedge clk) begin a <= 8'd200; b <= 8'd201; c <= 8'd7; end
        @(posedge clk) begin a <= 8'd255; b <= 8'd255; c <= 8'd255; end
        @(posedge clk) begin a <= 8'd0; b <= 8'd255; c <= 8'd1; end
        @(posedge clk) begin a <= 8'd128; b <= 8'd127; c <= 8'd129; end
        @(posedge clk) begin a <= 8'd5; b <= 8'd5; c <= 8'd6; end
        repeat (600) rnd();
        // asynchronous reset in the middle of the run
        @(posedge clk); #3 rst_n = 1'b0;
        repeat (2) rnd();
        @(posedge clk); #3 rst_n = 1'b1;
        repeat (600) rnd();
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "d", errors_d, errortime_d);
        else $display("Hint: Output '%s' has no mismatches.", "d");

        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
