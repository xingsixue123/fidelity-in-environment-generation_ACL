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

    task automatic send_byte(input logic [7:0] pat);
        int i;
        begin
            for (i = 7; i >= 0; i--) begin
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

        // Exact pattern 0111_0001
        send_byte(8'b0111_0001);
        // Immediately back-to-back second pattern
        send_byte(8'b0111_0001);
        // Reversed pattern 1000_1110 (must not match)
        send_byte(8'b1000_1110);
        // Single-bit near-misses (flip each of the 8 bits)
        for (k = 0; k < 8; k++) begin
            send_byte(8'b0111_0001 ^ (8'b1 << k));
        end
        // Pattern followed by padding
        send_byte(8'b0111_0001);
        repeat (3) begin @(posedge clk); a <= 1'b0; end

        // Async reset immediately while match is asserted
        send_byte(8'b0111_0001);
        @(posedge clk); a <= 1'b0; // match rises at this edge
        @(negedge clk); #1;
        rst_n = 1'b0; // must clear match asynchronously before next posedge
        @(posedge clk);
        @(negedge clk); #1;
        rst_n = 1'b1;

        // Random stream with frequent target injections
        for (k = 0; k < 30; k++) begin
            if ($urandom_range(0, 2) == 0)
                send_byte(8'b0111_0001);
            else
                send_byte($urandom_range(0, 255));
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
