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

    logic       rst_n, vld_in;
    logic [7:0] A, B;

    wire [15:0] lcm_out_ref, lcm_out_dut;
    wire [7:0]  mcd_out_ref, mcd_out_dut;
    wire        vld_out_ref, vld_out_dut;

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

    // Strictly check vld_out on every cycle; check lcm_out and mcd_out whenever vld_out_ref is asserted
    wire vld_match  = (vld_out_ref === (vld_out_ref ^ vld_out_dut ^ vld_out_ref));
    wire data_match = (!vld_out_ref) ? 1'b1 :
                      ({lcm_out_ref, mcd_out_ref} === ({lcm_out_ref, mcd_out_ref} ^ {lcm_out_dut, mcd_out_dut} ^ {lcm_out_ref, mcd_out_ref}));
    wire tb_match   = vld_match && data_match;

    task automatic run_pair(input [7:0] a_val, input [7:0] b_val, input bit spurious_vld);
        int guard;
        begin
            @(posedge clk);
            A      <= a_val;
            B      <= b_val;
            vld_in <= 1'b1;
            @(posedge clk);
            vld_in <= 1'b0;
            A      <= 8'd1;
            B      <= 8'd1;

            guard = 0;
            while (!vld_out_ref && guard < 300) begin
                @(posedge clk);
                if (spurious_vld && guard == 1) begin
                    // Pulse vld_in while busy to verify it is ignored
                    vld_in <= 1'b1; A <= 8'd99; B <= 8'd45;
                end else begin
                    vld_in <= 1'b0;
                end
                guard = guard + 1;
            end
            vld_in <= 1'b0;
            // Allow FINISH -> IDLE + 1 idle cycle
            repeat (2) @(posedge clk);
        end
    endtask

    integer k, seed;
    logic [7:0] ra, rb;

    initial begin
        seed = 32'h1313_5555;
        rst_n = 1'b0; vld_in = 1'b0; A = 8'd0; B = 8'd0;

        repeat (2) @(posedge clk);
        rst_n <= 1'b1;
        @(posedge clk);

        // Directed corner cases
        run_pair(8'd1,   8'd1,   1'b0);
        run_pair(8'd7,   8'd7,   1'b0);
        run_pair(8'd255, 8'd255, 1'b0);
        run_pair(8'd6,   8'd4,   1'b0);
        run_pair(8'd4,   8'd6,   1'b0);
        run_pair(8'd12,  8'd4,   1'b0);
        run_pair(8'd4,   8'd12,  1'b0);
        run_pair(8'd48,  8'd18,  1'b1); // tests spurious vld_in while busy
        run_pair(8'd84,  8'd36,  1'b0);
        run_pair(8'd255, 8'd254, 1'b0); // max 16-bit LCM = 64770, GCD = 1
        run_pair(8'd252, 8'd105, 1'b0);
        run_pair(8'd1,   8'd30,  1'b0);
        run_pair(8'd30,  8'd1,   1'b0);
        run_pair(8'd13,  8'd17,  1'b0);
        run_pair(8'd128, 8'd96,  1'b0);

        // Synchronous-safe mid-calculation reset
        @(posedge clk); A <= 8'd200; B <= 8'd3; vld_in <= 1'b1;
        @(posedge clk); vld_in <= 1'b0;
        repeat (5) @(posedge clk);
        @(negedge clk); #3;
        rst_n = 1'b0;
        @(posedge clk);
        @(posedge clk);
        rst_n <= 1'b1;
        @(posedge clk);

        // Verify clean recovery after mid-calculation reset
        run_pair(8'd24, 8'd36, 1'b0);

        // Randomized positive pairs
        for (k = 0; k < 25; k = k + 1) begin
            ra = 8'd1 + (($unsigned($random(seed))) % 255);
            rb = 8'd1 + (($unsigned($random(seed))) % 255);
            run_pair(ra, rb, 1'b0);
        end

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
        #2000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
