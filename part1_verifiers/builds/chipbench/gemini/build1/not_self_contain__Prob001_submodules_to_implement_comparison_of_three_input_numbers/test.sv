`timescale 1 ps/1 ps

module tb();
    logic       clk = 0;
    logic       rst_n;
    logic [7:0] a, b, c;
    logic [7:0] d_ref, d_dut;

    always #5 clk = ~clk;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b a=%0d b=%0d c=%0d ref=%0d dut=%0d",
                             $time, rst_n, a, b, c, d_ref, d_dut);
                errors++;
            end
        end
    end

    initial begin
        rst_n = 1'b1;
        a = 8'd200; b = 8'd150; c = 8'd100;
        #1;
        rst_n = 1'b0;
        #1;
        check_en = 1'b1;

        // Verify async reset holds d=0 before and across first clock edge
        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // All 6 strict orderings + equalities + unsigned boundary values (>127)
        @(posedge clk); a <= 8'd10;  b <= 8'd20;  c <= 8'd30;
        @(posedge clk); a <= 8'd10;  b <= 8'd30;  c <= 8'd20;
        @(posedge clk); a <= 8'd20;  b <= 8'd10;  c <= 8'd30;
        @(posedge clk); a <= 8'd20;  b <= 8'd30;  c <= 8'd10;
        @(posedge clk); a <= 8'd30;  b <= 8'd10;  c <= 8'd20;
        @(posedge clk); a <= 8'd30;  b <= 8'd20;  c <= 8'd10;
        @(posedge clk); a <= 8'd255; b <= 8'd128; c <= 8'd127;
        @(posedge clk); a <= 8'd128; b <= 8'd255; c <= 8'd200;
        @(posedge clk); a <= 8'd0;   b <= 8'd255; c <= 8'd128;
        @(posedge clk); a <= 8'd77;  b <= 8'd77;  c <= 8'd77;
        @(posedge clk); a <= 8'd50;  b <= 8'd50;  c <= 8'd90;
        @(posedge clk); a <= 8'd90;  b <= 8'd50;  c <= 8'd50;
        @(posedge clk); a <= 8'd50;  b <= 8'd90;  c <= 8'd50;
        @(posedge clk); a <= 8'd255; b <= 8'd255; c <= 8'd254;
        repeat (3) @(posedge clk);

        // Mid-run async reset between clock edges (check immediate d -> 0 before posedge)
        @(negedge clk);
        #2;
        rst_n = 1'b0;
        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // Randomized stress
        repeat (200) begin
            @(posedge clk);
            a <= $urandom_range(0, 255);
            b <= $urandom_range(0, 255);
            c <= $urandom_range(0, 255);
        end
        repeat (3) @(posedge clk);
        #4;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
