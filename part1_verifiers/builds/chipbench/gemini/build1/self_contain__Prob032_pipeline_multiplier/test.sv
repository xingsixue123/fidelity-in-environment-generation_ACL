`timescale 1 ps/1 ps

module tb();
    logic       clk = 0;
    logic       rst_n;
    logic [3:0] mul_a, mul_b;
    logic [7:0] mul_out_ref, mul_out_dut;

    always #5 clk = ~clk;

    RefModule good1 (
        .clk     (clk),
        .rst_n   (rst_n),
        .mul_a   (mul_a),
        .mul_b   (mul_b),
        .mul_out (mul_out_ref)
    );

    TopModule top_module1 (
        .clk     (clk),
        .rst_n   (rst_n),
        .mul_a   (mul_a),
        .mul_b   (mul_b),
        .mul_out (mul_out_dut)
    );

    wire tb_match = (mul_out_ref === (mul_out_ref ^ mul_out_dut ^ mul_out_ref));

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 15)
                    $display("Mismatch at time %0t: rst_n=%b a=%0d b=%0d ref=%0d dut=%0d",
                             $time, rst_n, mul_a, mul_b, mul_out_ref, mul_out_dut);
                errors++;
            end
        end
    end

    initial begin
        int k;
        logic [7:0] idx;
        rst_n = 1'b1;
        mul_a = 4'd15;
        mul_b = 4'd15;
        #1;
        rst_n = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // Exhaustively stream all 256 (mul_a, mul_b) pairs back-to-back using bijective permutation (k*37 + 13) mod 256
        for (k = 0; k < 256; k++) begin
            idx   = (k * 37 + 13) & 8'hFF;
            mul_a <= idx[7:4];
            mul_b <= idx[3:0];
            @(posedge clk);
        end
        mul_a <= 4'd0;
        mul_b <= 4'd0;
        repeat (3) @(posedge clk);

        // Mid-pipeline async reset (verify stage 1 and stage 2 both clear immediately!)
        mul_a <= 4'd15; mul_b <= 4'd15; @(posedge clk);
        mul_a <= 4'd14; mul_b <= 4'd13; @(posedge clk);
        mul_a <= 4'd12; mul_b <= 4'd11; @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b0;
        mul_a = 4'd9;
        mul_b = 4'd7;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;
        // Cycle 1 after reset must still output 0, cycle 2 outputs 9*7 = 63!
        repeat (4) begin
            mul_a <= $urandom_range(1, 15);
            mul_b <= $urandom_range(1, 15);
            @(posedge clk);
        end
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
