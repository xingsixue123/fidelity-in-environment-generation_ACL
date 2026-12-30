`timescale 1 ps/1 ps

module tb();
    logic clk = 0;
    logic rst_n, a;
    logic match_ref, match_dut;

    always #5 clk = ~clk;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b a=%b ref=%b dut=%b", $time, rst_n, a, match_ref, match_dut);
                errors++;
            end
        end
    end

    task automatic send_bits(input logic [8:0] pat);
        int i;
        begin
            for (i = 8; i >= 0; i--) begin
                @(posedge clk);
                a <= pat[i];
            end
        end
    endtask

    initial begin
        int k;
        rst_n = 1'b1;
        a     = 1'b0;
        #1;
        rst_n = 1'b0;
        #1;
        check_en = 1'b1;

        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;

        // Test all 8 middle don't-care combinations 011_XXX_110
        for (k = 0; k < 8; k++) begin
            send_bits({3'b011, k[2:0], 3'b110});
        end

        // Overlapping matches: 011_011_110_110 (two overlapping matches!)
        send_bits(9'b011_011_110);
        @(posedge clk); a <= 1'b1;
        @(posedge clk); a <= 1'b1;
        @(posedge clk); a <= 1'b0;

        // Near misses (flip each constrained bit in front/back)
        send_bits(9'b111_000_110);
        send_bits(9'b001_000_110);
        send_bits(9'b010_000_110);
        send_bits(9'b011_000_010);
        send_bits(9'b011_000_100);
        send_bits(9'b011_000_111);

        // Async reset while match is high
        send_bits(9'b011_101_110);
        @(posedge clk); a <= 1'b0; // match rises here
        @(negedge clk); #1;
        rst_n = 1'b0;
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;

        // Randomized bitstream with frequent valid patterns
        for (k = 0; k < 40; k++) begin
            if ($urandom_range(0, 2) == 0)
                send_bits({3'b011, $urandom_range(0, 7) & 3'h7, 3'b110});
            else
                send_bits($urandom_range(0, 511));
        end
        repeat (4) @(posedge clk);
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
