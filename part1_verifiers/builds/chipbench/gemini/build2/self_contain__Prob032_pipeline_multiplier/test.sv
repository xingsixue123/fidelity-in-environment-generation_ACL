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
    logic [3:0] mul_a, mul_b;

    wire [7:0] mul_out_ref, mul_out_dut;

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

    integer a_i, b_i, seed;

    initial begin
        seed = 32'h3232_DEF0;
        rst_n = 1'b0; mul_a = 4'hF; mul_b = 4'hF;

        repeat (2) @(posedge clk);
        // Release reset with non-zero inputs (15*15=225) -> verifies exact 2-cycle pipeline latency!
        rst_n <= 1'b1;

        // Exhaustive sweep of all 256 (mul_a, mul_b) pairs back-to-back
        for (a_i = 0; a_i < 16; a_i = a_i + 1) begin
            for (b_i = 0; b_i < 16; b_i = b_i + 1) begin
                @(posedge clk);
                mul_a <= a_i[3:0];
                mul_b <= b_i[3:0];
            end
        end

        // Drain pipeline
        repeat (3) begin @(posedge clk); mul_a <= 4'h0; mul_b <= 4'h0; end

        // Mid-pipeline async reset while stage 1 and mul_out are non-zero
        @(posedge clk); mul_a <= 4'hF; mul_b <= 4'hE;
        @(posedge clk); mul_a <= 4'hD; mul_b <= 4'hC;
        @(posedge clk); mul_a <= 4'hB; mul_b <= 4'hA;
        @(negedge clk);
        rst_n <= 1'b0; // mul_out MUST immediately drop to 0 asynchronously and stage 1 flushed!
        @(posedge clk); mul_a <= 4'h3; mul_b <= 4'h5;
        @(posedge clk); rst_n <= 1'b1;
        repeat (4) begin @(posedge clk); mul_a <= 4'h0; mul_b <= 4'h0; end

        // Randomized back-to-back stress (tests independence of consecutive pipeline items)
        repeat (200) begin
            @(posedge clk);
            mul_a <= $random(seed);
            mul_b <= $random(seed);
        end

        repeat (3) @(posedge clk);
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
