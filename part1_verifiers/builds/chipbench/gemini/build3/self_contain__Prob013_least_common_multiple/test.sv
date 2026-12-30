`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg       rst_n;
    reg [7:0] A;
    reg [7:0] B;
    reg       vld_in;

    wire [15:0] lcm_out_ref, lcm_out_dut;
    wire [7:0]  mcd_out_ref, mcd_out_dut;
    wire        vld_out_ref, vld_out_dut;

    RefModule u_ref (
        .clk     (clk),
        .rst_n   (rst_n),
        .A       (A),
        .B       (B),
        .vld_in  (vld_in),
        .lcm_out (lcm_out_ref),
        .mcd_out (mcd_out_ref),
        .vld_out (vld_out_ref)
    );

    TopModule u_dut (
        .clk     (clk),
        .rst_n   (rst_n),
        .A       (A),
        .B       (B),
        .vld_in  (vld_in),
        .lcm_out (lcm_out_dut),
        .mcd_out (mcd_out_dut),
        .vld_out (vld_out_dut)
    );

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire        vld_match  = (vld_out_ref === (vld_out_ref ^ vld_out_dut ^ vld_out_ref));
    wire [23:0] data_ref   = {lcm_out_ref, mcd_out_ref};
    wire [23:0] data_dut   = {lcm_out_dut, mcd_out_dut};
    wire        data_match = (data_ref === (data_ref ^ data_dut ^ data_ref));

    always @(posedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!vld_match || ((vld_out_ref === 1'b1) && !data_match)) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst_n=%b vin=%b A=%0d B=%0d | ref=(v=%b,mcd=%0d,lcm=%0d) dut=(v=%b,mcd=%0d,lcm=%0d)",
                             $time, rst_n, vld_in, A, B,
                             vld_out_ref, mcd_out_ref, lcm_out_ref,
                             vld_out_dut, mcd_out_dut, lcm_out_dut);
                errors++;
            end
        end
    end

    task automatic sync_safe_reset();
        begin
            check_en <= 1'b0;
            rst_n    <= 1'b0;
            vld_in   <= 1'b0;
            A        <= 8'd0;
            B        <= 8'd0;
            @(posedge clk); // both sync and async reset take effect by this edge
            check_en <= 1'b1;
            @(posedge clk);
            rst_n    <= 1'b1;
        end
    endtask

    task automatic run_pair(input [7:0] a_val, input [7:0] b_val, input integer idle_gap);
        integer guard;
        reg done;
        begin
            A      <= a_val;
            B      <= b_val;
            vld_in <= 1'b1;
            @(posedge clk);
            vld_in <= 1'b0;
            A      <= 8'd0;
            B      <= 8'd0;

            done  = 1'b0;
            guard = 0;
            while (!done && (guard < 300)) begin
                @(posedge clk);
                #1;
                if (vld_out_ref === 1'b1)
                    done = 1'b1;
                guard = guard + 1;
            end

            // Wait for FINISH -> IDLE transition
            @(posedge clk);
            repeat (idle_gap) @(posedge clk);
        end
    endtask

    integer i, seed;
    reg [31:0] rval;
    reg [7:0]  ra, rb;

    initial begin
        rst_n  <= 1'b0;
        vld_in <= 1'b0;
        A      <= 8'd0;
        B      <= 8'd0;

        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst_n <= 1'b1;

        // 1. Edge cases: (1,1), A==B, (12,18), (18,12)
        run_pair(8'd1,   8'd1,   1);
        run_pair(8'd7,   8'd7,   0);
        run_pair(8'd255, 8'd255, 1);
        run_pair(8'd12,  8'd18,  0);
        run_pair(8'd18,  8'd12,  1);

        // 2. Coprime max-product and worst-case subtraction counts
        run_pair(8'd255, 8'd254, 1); // LCM = 64770 (near 16-bit max!)
        run_pair(8'd254, 8'd255, 0);
        run_pair(8'd255, 8'd1,   1);
        run_pair(8'd1,   8'd255, 0);
        run_pair(8'd251, 8'd241, 1); // two large primes

        // 3. Powers of 2 and multiples
        run_pair(8'd128, 8'd64,  0);
        run_pair(8'd16,  8'd128, 1);
        run_pair(8'd32,  8'd32,  0);
        run_pair(8'd48,  8'd180, 1);
        run_pair(8'd144, 8'd96,  0);

        // 4. Mid-calculation sync-safe reset
        A      <= 8'd255;
        B      <= 8'd254;
        vld_in <= 1'b1;
        @(posedge clk);
        vld_in <= 1'b0;
        repeat (10) @(posedge clk); // interrupt mid-CALC
        sync_safe_reset();
        // Verify clean recovery
        run_pair(8'd12, 8'd18, 1);
        run_pair(8'd35, 8'd49, 0);

        // 5. Random positive pairs (A, B in 1..255)
        seed = 32'h1313_ABCD;
        for (i = 0; i < 40; i = i + 1) begin
            rval = $random(seed);
            ra   = (rval[7:0]  == 8'd0) ? 8'd1 : rval[7:0];
            rb   = (rval[15:8] == 8'd0) ? 8'd1 : rval[15:8];
            run_pair(ra, rb, rval[17:16]);
        end

        repeat (2) @(posedge clk);
        #2 $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
