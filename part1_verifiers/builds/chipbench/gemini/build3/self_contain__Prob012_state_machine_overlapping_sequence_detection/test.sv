`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst;
    reg data;

    wire flag_ref;
    wire flag_dut;

    RefModule u_ref (
        .clk  (clk),
        .rst  (rst),
        .data (data),
        .flag (flag_ref)
    );

    TopModule u_dut (
        .clk  (clk),
        .rst  (rst),
        .data (data),
        .flag (flag_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire tb_match = (flag_ref === (flag_ref ^ flag_dut ^ flag_ref));

    always @(posedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst=%b data=%b | ref=%b dut=%b",
                             $time, rst, data, flag_ref, flag_dut);
                errors++;
            end
        end
    end

    task automatic send_bit(input reg b);
        begin
            data <= b;
            @(posedge clk);
        end
    endtask

    task automatic sync_safe_reset();
        begin
            check_en <= 1'b0;
            rst      <= 1'b0;
            data     <= 1'b0;
            @(posedge clk); // both sync and async reset take effect by this edge
            check_en <= 1'b1;
            @(posedge clk);
            rst      <= 1'b1;
        end
    endtask

    integer i, seed;
    reg [31:0] rval;

    initial begin
        rst  <= 1'b0;
        data <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst <= 1'b1;

        // 1. Prompt example: "10110111" (overlapping, must detect twice)
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b1);
        send_bit(1'b1); // S4 -> flag on next edge
        send_bit(1'b0); // S4->S2, flag=1
        send_bit(1'b1); // S2->S3
        send_bit(1'b1); // S3->S4 -> flag on next edge
        send_bit(1'b1); // S4->S1, flag=1
        send_bit(1'b0);
        send_bit(1'b0);

        // 2. Back-to-back: "10111011" (tests S4 --1--> S1)
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b1);
        send_bit(1'b1); // S4
        send_bit(1'b1); // S4->S1, flag=1
        send_bit(1'b0); // S1->S2
        send_bit(1'b1); // S2->S3
        send_bit(1'b1); // S3->S4
        send_bit(1'b0); // S4->S2, flag=1
        send_bit(1'b0);

        // 3. Quad overlapping: "1011011011011" (4 matches)
        send_bit(1'b1); send_bit(1'b0); send_bit(1'b1); send_bit(1'b1);
        send_bit(1'b0); send_bit(1'b1); send_bit(1'b1);
        send_bit(1'b0); send_bit(1'b1); send_bit(1'b1);
        send_bit(1'b0); send_bit(1'b1); send_bit(1'b1);
        send_bit(1'b0); send_bit(1'b0);

        // 4. "101011" (tests S3 --0--> S2 transition!)
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b1);
        send_bit(1'b0); // S3->S2
        send_bit(1'b1); // S2->S3
        send_bit(1'b1); // S3->S4
        send_bit(1'b0); // flag=1
        send_bit(1'b0);

        // 5. Near-misses: 0000, 1111, 1001, 1010, 11010
        send_bit(1'b0); send_bit(1'b0); send_bit(1'b0); send_bit(1'b0);
        send_bit(1'b1); send_bit(1'b1); send_bit(1'b1); send_bit(1'b1);
        send_bit(1'b0); send_bit(1'b0); send_bit(1'b1); send_bit(1'b0);
        send_bit(1'b0); send_bit(1'b1); send_bit(1'b0); send_bit(1'b1);
        send_bit(1'b0); send_bit(1'b0);

        // 6. Sync-safe reset right after entering S4 (before flag would assert)
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b1);
        send_bit(1'b1); // now in S4
        sync_safe_reset();
        send_bit(1'b0);
        send_bit(1'b0);

        // 7. Sync-safe reset while flag == 1
        send_bit(1'b1);
        send_bit(1'b0);
        send_bit(1'b1);
        send_bit(1'b1);
        send_bit(1'b0); // flag == 1 now
        sync_safe_reset();

        // 8. Long random stream (~600 cycles)
        seed = 32'h1210_1101;
        for (i = 0; i < 600; i = i + 1) begin
            rval = $random(seed);
            send_bit(rval[0]);
        end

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
