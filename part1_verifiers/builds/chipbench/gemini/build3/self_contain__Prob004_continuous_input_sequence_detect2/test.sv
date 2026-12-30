`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst_n;
    reg data;
    reg data_valid;

    wire match_ref;
    wire match_dut;

    RefModule u_ref (
        .clk        (clk),
        .rst_n      (rst_n),
        .data       (data),
        .data_valid (data_valid),
        .match      (match_ref)
    );

    TopModule u_dut (
        .clk        (clk),
        .rst_n      (rst_n),
        .data       (data),
        .data_valid (data_valid),
        .match      (match_dut)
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
                    $display("Mismatch at time %0t: rst_n=%b dv=%b data=%b | ref=%b dut=%b",
                             $time, rst_n, data_valid, data, match_ref, match_dut);
                errors++;
            end
        end
    end

    task automatic step(input reg dv, input reg d);
        begin
            data_valid <= dv;
            data       <= d;
            @(posedge clk);
        end
    endtask

    integer i, seed;
    reg [31:0] rval;

    initial begin
        rst_n      <= 1'b0;
        data       <= 1'b0;
        data_valid <= 1'b0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // 1. Overlapping test: 0110110 (must match ONCE only!)
        step(1'b1, 1'b0);
        step(1'b1, 1'b1);
        step(1'b1, 1'b1);
        step(1'b1, 1'b0); // enters S4 -> match=1 on next cycle
        step(1'b1, 1'b1); // S4 with data=1 -> S0 (non-overlapping!)
        step(1'b1, 1'b1);
        step(1'b1, 1'b0);
        step(1'b0, 1'b0);

        // 2. Back-to-back test: 0110_0110 (must match TWICE!)
        step(1'b1, 1'b0);
        step(1'b1, 1'b1);
        step(1'b1, 1'b1);
        step(1'b1, 1'b0); // match #1
        step(1'b1, 1'b0); // S4 with data=0 -> S1
        step(1'b1, 1'b1);
        step(1'b1, 1'b1);
        step(1'b1, 1'b0); // match #2
        step(1'b0, 1'b1); // bubble during accept cycle -> S4 goes to S0!

        // 3. Verify bubbles (data_valid=0) mid-sequence preserve state
        step(1'b1, 1'b0); // S1
        step(1'b0, 1'b1); // ignored
        step(1'b0, 1'b0); // ignored
        step(1'b1, 1'b1); // S2
        step(1'b0, 1'b0); // ignored
        step(1'b1, 1'b1); // S3
        step(1'b0, 1'b1); // ignored
        step(1'b1, 1'b0); // S4 -> match=1!
        step(1'b0, 1'b0); // data_valid=0 in S4 -> drops match and restarts at S0!
        step(1'b0, 1'b0); // match must stay 0

        // 4. Verify data_valid=0 in S4 followed by 110 does NOT match
        step(1'b1, 1'b0);
        step(1'b1, 1'b1);
        step(1'b1, 1'b1);
        step(1'b1, 1'b0); // S4
        step(1'b0, 1'b0); // S4 -> S0
        step(1'b1, 1'b1);
        step(1'b1, 1'b1);
        step(1'b1, 1'b0); // ends in S1, no match

        // 5. Prefix reuse before accept: 00110, 010110, 01110110
        step(1'b1, 1'b0);
        step(1'b1, 1'b0);
        step(1'b1, 1'b1);
        step(1'b1, 1'b1);
        step(1'b1, 1'b0); // match
        step(1'b1, 1'b0); // S1
        step(1'b1, 1'b1); // S2
        step(1'b1, 1'b0); // S1
        step(1'b1, 1'b1); // S2
        step(1'b1, 1'b1); // S3
        step(1'b1, 1'b0); // match
        step(1'b1, 1'b0); // S1
        step(1'b1, 1'b1); // S2
        step(1'b1, 1'b1); // S3
        step(1'b1, 1'b1); // S0
        step(1'b1, 1'b0); // S1
        step(1'b1, 1'b1); // S2
        step(1'b1, 1'b1); // S3
        step(1'b1, 1'b0); // match
        step(1'b0, 1'b0);

        // 6. Sync-safe reset during accept state (match == 1)
        step(1'b1, 1'b0);
        step(1'b1, 1'b1);
        step(1'b1, 1'b1);
        step(1'b1, 1'b0); // now in S4, match == 1
        check_en   <= 1'b0;
        rst_n      <= 1'b0;
        data_valid <= 1'b0;
        @(posedge clk); // both sync and async reset take effect by this edge
        check_en <= 1'b1;
        @(posedge clk); // check match==0 while rst_n==0
        rst_n <= 1'b1;

        // 7. Sync-safe reset mid-sequence (after 011), then 0 -> must NOT match
        step(1'b1, 1'b0);
        step(1'b1, 1'b1);
        step(1'b1, 1'b1);
        check_en   <= 1'b0;
        rst_n      <= 1'b0;
        data_valid <= 1'b0;
        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;
        step(1'b1, 1'b0);
        step(1'b0, 1'b0);

        // 8. Random stress (~500 cycles)
        seed = 32'h4815_1623;
        for (i = 0; i < 500; i = i + 1) begin
            rval = $random(seed);
            step(rval[1] | rval[2], rval[0]);
        end

        @(posedge clk);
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
