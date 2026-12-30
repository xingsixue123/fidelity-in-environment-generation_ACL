`timescale 1 ps/1 ps

module tb();
    logic        clk = 0;
    logic        rst_n, vld_in;
    logic [7:0]  A, B;

    logic [15:0] lcm_out_ref, lcm_out_dut;
    logic [7:0]  mcd_out_ref, mcd_out_dut;
    logic        vld_out_ref, vld_out_dut;

    always #5 clk = ~clk;

    RefModule good1 (
        .clk     (clk),
        .rst_n   (rst_n),
        .A       (A),
        .B       (B),
        .vld_in  (vld_in),
        .lcm_out (lcm_out_ref),
        .mcd_out (mcd_out_ref),
        .vld_out (vld_out_ref)
    );

    TopModule top_module1 (
        .clk     (clk),
        .rst_n   (rst_n),
        .A       (A),
        .B       (B),
        .vld_in  (vld_in),
        .lcm_out (lcm_out_dut),
        .mcd_out (mcd_out_dut),
        .vld_out (vld_out_dut)
    );

    wire vld_ok  = (vld_out_ref === (vld_out_ref ^ vld_out_dut ^ vld_out_ref));
    wire data_ok = (!vld_out_ref) ||
                   (({lcm_out_ref, mcd_out_ref} === ({lcm_out_ref, mcd_out_ref} ^ {lcm_out_dut, mcd_out_dut} ^ {lcm_out_ref, mcd_out_ref})));
    wire tb_match = vld_ok && data_ok;

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: A=%0d B=%0d ref=(v=%b gcd=%0d lcm=%0d) dut=(v=%b gcd=%0d lcm=%0d)",
                             $time, A, B, vld_out_ref, mcd_out_ref, lcm_out_ref, vld_out_dut, mcd_out_dut, lcm_out_dut);
                errors++;
            end
        end
    end

    task automatic run_pair(input logic [7:0] a_v, input logic [7:0] b_v);
        int lim;
        begin
            A      <= a_v;
            B      <= b_v;
            vld_in <= 1'b1;
            @(posedge clk);
            vld_in <= 1'b0;
            A      <= 8'd0;
            B      <= 8'd0;
            lim = 0;
            while (!vld_out_ref && lim < 300) begin
                @(posedge clk);
                lim++;
            end
            // Wait 2 cycles past vld_out pulse to ensure vld_out drops cleanly and module returns to IDLE
            repeat (2) @(posedge clk);
        end
    endtask

    initial begin
        int k;
        rst_n  = 1'b1;
        vld_in = 1'b0;
        A      = 8'd0;
        B      = 8'd0;
        #1;
        rst_n  = 1'b0;

        repeat (2) @(posedge clk);
        check_en <= 1'b1;
        rst_n    <= 1'b1;
        @(posedge clk);

        // Directed corner cases
        run_pair(8'd1,   8'd1);
        run_pair(8'd7,   8'd7);
        run_pair(8'd255, 8'd255);
        run_pair(8'd12,  8'd8);
        run_pair(8'd8,   8'd12);
        run_pair(8'd12,  8'd4);
        run_pair(8'd5,   8'd25);
        run_pair(8'd13,  8'd17);
        run_pair(8'd255, 8'd254); // LCM = 64770 (full 16-bit range!)
        run_pair(8'd240, 8'd144);
        run_pair(8'd100, 8'd75);
        run_pair(8'd1,   8'd200);
        run_pair(8'd200, 8'd1);

        // Mid-calculation reset (while vld_out==0 so sync/async agree!)
        A <= 8'd250; B <= 8'd3; vld_in <= 1'b1;
        @(posedge clk);
        vld_in <= 1'b0;
        repeat (5) @(posedge clk);
        rst_n <= 1'b0;
        repeat (2) @(posedge clk);
        rst_n <= 1'b1;
        @(posedge clk);
        run_pair(8'd18, 8'd24);

        // Randomized positive pairs
        for (k = 0; k < 25; k++) begin
            run_pair($urandom_range(1, 255), $urandom_range(1, 255));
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
