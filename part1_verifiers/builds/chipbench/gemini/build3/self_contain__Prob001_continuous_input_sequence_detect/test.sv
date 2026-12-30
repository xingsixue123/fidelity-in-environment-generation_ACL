`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst_n;
    reg a;

    wire match_ref;
    wire match_dut;

    RefModule u_ref (
        .clk   (clk),
        .rst_n (rst_n),
        .a     (a),
        .match (match_ref)
    );

    TopModule u_dut (
        .clk   (clk),
        .rst_n (rst_n),
        .a     (a),
        .match (match_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire tb_match = (match_ref === (match_ref ^ match_dut ^ match_ref));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b a=%b | ref=%b dut=%b",
                             $time, rst_n, a, match_ref, match_dut);
                errors++;
            end
        end
    end

    task automatic send_bit(input reg bit_val);
        begin
            a <= bit_val;
            @(posedge clk);
        end
    endtask

    task automatic send_vec8(input [7:0] vec);
        integer k;
        begin
            for (k = 7; k >= 0; k = k - 1) begin
                send_bit(vec[k]);
            end
        end
    endtask

    integer i, b, seed;
    reg [31:0] rval;

    initial begin
        rst_n <= 1'b0;
        a     <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // 1. Rely on initial 0 in shift register: feed 1,1,1,0,0,0,1 (7 bits) + 2 flush bits
        send_bit(1'b1);
        send_bit(1'b1);
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b0);
        send_bit(1'b0);
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b0);

        // 2. Back-to-back full matches: 0111_0001 followed immediately by 0111_0001
        send_vec8(8'b0111_0001);
        send_vec8(8'b0111_0001);
        send_bit(1'b0);
        send_bit(1'b0);

        // 3. Near-overlap trap: 0111_0001 followed by 110001 (must match only once)
        send_vec8(8'b0111_0001);
        send_bit(1'b1);
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b0);
        send_bit(1'b0);
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b0);

        // 4. All 8 single-bit flip near-misses of 0111_0001
        for (b = 0; b < 8; b = b + 1) begin
            rst_n <= 1'b0;
            a     <= 1'b0;
            @(posedge clk);
            rst_n <= 1'b1;
            send_vec8(8'b0111_0001 ^ (8'b1 << b));
            send_bit(1'b0);
            send_bit(1'b0);
        end

        // 5. Mid-stream async reset while match == 1
        send_vec8(8'b0111_0001);
        send_bit(1'b0); // on this posedge, match becomes 1
        @(negedge clk);
        rst_n <= 1'b0;  // async reset must clear match before next posedge
        @(posedge clk);
        rst_n <= 1'b1;
        send_bit(1'b0);
        send_bit(1'b0);

        // 6. Async reset right before match latches (after shifting 0111_0001, before next posedge)
        send_vec8(8'b0111_0001);
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;
        send_bit(1'b0);
        send_bit(1'b0);

        // 7. Async reset mid-shift (after 0111_000), then feed 1 -> must NOT match
        send_bit(1'b0);
        send_bit(1'b1);
        send_bit(1'b1);
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b0);
        send_bit(1'b0);
        @(negedge clk);
        rst_n <= 1'b0;
        @(posedge clk);
        rst_n <= 1'b1;
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b0);

        // 8. Random stream with occasional injected target patterns
        seed = 32'h1357_2468;
        for (i = 0; i < 600; i = i + 1) begin
            rval = $random(seed);
            if ((rval % 40) == 0) begin
                send_vec8(8'b0111_0001);
            end else begin
                send_bit(rval[0]);
            end
        end

        // Final flush
        send_bit(1'b0);
        send_bit(1'b0);
        #2 $finish;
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
