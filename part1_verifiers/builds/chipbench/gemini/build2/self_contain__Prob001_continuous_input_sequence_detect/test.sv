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

    task automatic send_bits(input [7:0] pat);
        int k;
        begin
            for (k = 7; k >= 0; k = k - 1) begin
                @(posedge clk);
                a <= pat[k];
            end
        end
    endtask

    integer b, seed;

    initial begin
        seed = 32'h0101_AAAA;
        rst_n = 1'b0; a = 1'b0;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;

        // Exact pattern 0111_0001
        send_bits(8'b0111_0001);
        repeat (3) begin @(posedge clk); a <= 1'b0; end

        // Back-to-back exact patterns
        send_bits(8'b0111_0001);
        send_bits(8'b0111_0001);
        repeat (2) begin @(posedge clk); a <= 1'b1; end

        // Near-misses differing in each of the 8 bit positions
        for (b = 0; b < 8; b = b + 1) begin
            send_bits(8'b0111_0001 ^ (8'd1 << b));
            repeat (2) begin @(posedge clk); a <= 1'b0; end
        end

        // Pattern preceded by extra leading 0s and 1s
        @(posedge clk); a <= 1'b0;
        @(posedge clk); a <= 1'b0;
        send_bits(8'b0111_0001);
        @(posedge clk); a <= 1'b1;
        send_bits(8'b0111_0001);

        // Async reset assertion at negedge clk right when match==1
        @(posedge clk); a <= 1'b0; // edge where a_tem==0111_0001 -> match becomes 1
        @(negedge clk);
        rst_n <= 1'b0; // match must drop to 0 asynchronously!
        @(posedge clk);
        rst_n <= 1'b1;

        // Immediately after reset, sending 1110001 (7 bits) with reset-cleared 0 in MSB forms 0111_0001!
        // Wait: after reset a_tem=0000_0000, shifting in 1,1,1,0,0,0,1 produces 0111_0001!
        @(posedge clk); a <= 1'b1;
        @(posedge clk); a <= 1'b1;
        @(posedge clk); a <= 1'b1;
        @(posedge clk); a <= 1'b0;
        @(posedge clk); a <= 1'b0;
        @(posedge clk); a <= 1'b0;
        @(posedge clk); a <= 1'b1;
        repeat (3) begin @(posedge clk); a <= 1'b0; end

        // Random stream with periodic injected target patterns
        for (b = 0; b < 300; b = b + 1) begin
            if ((b % 37) == 0) begin
                send_bits(8'b0111_0001);
            end else begin
                @(posedge clk);
                a <= $random(seed);
            end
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
