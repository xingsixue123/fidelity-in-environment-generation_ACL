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

    logic rst_n, a;
    wire  match_ref, match_dut;

    RefModule good1 (
        .clk   (clk),
        .rst_n (rst_n),
        .a     (a),
        .match (match_ref)
    );

    TopModule top_module1 (
        .clk   (clk),
        .rst_n (rst_n),
        .a     (a),
        .match (match_dut)
    );

    wire tb_match = (match_ref === (match_ref ^ match_dut ^ match_ref));

    task automatic send_bits9(input [8:0] pat);
        int k;
        begin
            for (k = 8; k >= 0; k = k - 1) begin
                @(posedge clk);
                a <= pat[k];
            end
        end
    endtask

    integer m, b, seed;

    initial begin
        seed = 32'h0202_BBBB;
        rst_n = 1'b0; a = 1'b0;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // Test all 8 middle don't-care values XXX for 011_XXX_110
        for (m = 0; m < 8; m = m + 1) begin
            send_bits9({3'b011, m[2:0], 3'b110});
            repeat (2) begin @(posedge clk); a <= 1'b0; end
        end

        // Test overlapping occurrences: 011_011_110_110 (matches at bit 8 and bit 11)
        send_bits9(9'b011_011_110);
        @(posedge clk); a <= 1'b1;
        @(posedge clk); a <= 1'b1;
        @(posedge clk); a <= 1'b0;
        repeat (3) begin @(posedge clk); a <= 1'b0; end

        // Near-misses in front 3 bits and back 3 bits
        for (b = 0; b < 3; b = b + 1) begin
            send_bits9({(3'b011 ^ (3'd1 << b)), 3'b101, 3'b110});
            send_bits9({3'b011, 3'b010, (3'b110 ^ (3'd1 << b))});
        end

        // Async reset right while match==1
        send_bits9(9'b011_101_110);
        @(posedge clk); a <= 1'b0; // 1st edge after last bit: shift_reg holds pattern
        @(posedge clk); a <= 1'b0; // 2nd edge: match goes 1
        @(negedge clk);
        rst_n <= 1'b0; // match must drop to 0 asynchronously!
        @(posedge clk);
        rst_n <= 1'b1;
        repeat (2) @(posedge clk);

        // Random stream
        repeat (400) begin
            @(posedge clk);
            a <= $random(seed);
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
