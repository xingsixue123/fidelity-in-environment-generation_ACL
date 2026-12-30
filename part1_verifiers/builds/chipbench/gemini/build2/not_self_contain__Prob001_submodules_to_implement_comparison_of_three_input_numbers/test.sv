`timescale 1 ps/1 ps

module tb();

    typedef struct packed {
        int errors;
        int errortime;
        int clocks;
    } stats;

    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [7:0] a, b, c;

    wire [7:0] d_ref;
    wire [7:0] d_dut;

    RefModule good1 (
        .clk   (clk),
        .rst_n (rst_n),
        .a     (a),
        .b     (b),
        .c     (c),
        .d     (d_ref)
    );

    TopModule top_module1 (
        .clk   (clk),
        .rst_n (rst_n),
        .a     (a),
        .b     (b),
        .c     (c),
        .d     (d_dut)
    );

    wire tb_match = (d_ref === (d_ref ^ d_dut ^ d_ref));

    integer seed;

    initial begin
        seed = 32'h1101_5678;
        rst_n = 1'b0;
        a = 8'd100; b = 8'd200; c = 8'd150;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // First two cycles after reset release verify 2-cycle latency (d stays 0 after 1st edge, 100 after 2nd edge)
        @(posedge clk); a <= 8'd10;  b <= 8'd20;  c <= 8'd30;
        @(posedge clk); a <= 8'd10;  b <= 8'd30;  c <= 8'd20;
        @(posedge clk); a <= 8'd20;  b <= 8'd10;  c <= 8'd30;
        @(posedge clk); a <= 8'd30;  b <= 8'd10;  c <= 8'd20;
        @(posedge clk); a <= 8'd20;  b <= 8'd30;  c <= 8'd10;
        @(posedge clk); a <= 8'd30;  b <= 8'd20;  c <= 8'd10;

        // Ties and unsigned MSB boundaries (catches signed comparison bugs)
        @(posedge clk); a <= 8'd50;  b <= 8'd50;  c <= 8'd80;
        @(posedge clk); a <= 8'd80;  b <= 8'd50;  c <= 8'd50;
        @(posedge clk); a <= 8'd50;  b <= 8'd80;  c <= 8'd50;
        @(posedge clk); a <= 8'd77;  b <= 8'd77;  c <= 8'd77;
        @(posedge clk); a <= 8'hFF;  b <= 8'h80;  c <= 8'h7F;
        @(posedge clk); a <= 8'h80;  b <= 8'hFF;  c <= 8'h81;
        @(posedge clk); a <= 8'h00;  b <= 8'hFF;  c <= 8'h80;
        @(posedge clk); a <= 8'hFF;  b <= 8'hFE;  c <= 8'hFD;
        repeat (3) @(posedge clk);

        // Asynchronous active-low reset mid-cycle (at negedge clk) while output is non-zero
        @(negedge clk);
        rst_n <= 1'b0;
        a <= 8'd250; b <= 8'd240; c <= 8'd230;
        @(posedge clk);
        rst_n <= 1'b1;
        repeat (4) @(posedge clk);

        // Randomized stress
        repeat (300) begin
            @(posedge clk);
            a <= $random(seed);
            b <= $random(seed);
            c <= $random(seed);
        end

        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk, negedge clk) begin
        #1;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
