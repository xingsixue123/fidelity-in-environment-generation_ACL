`timescale 1 ps/1 ps

module tb();
    logic        clk = 0;
    logic        rst;
    logic        signed_div_i;
    logic [31:0] opdata1_i;
    logic [31:0] opdata2_i;
    logic        start_i;
    logic        annul_i;

    logic [63:0] result_o_ref, result_o_dut;
    logic        ready_o_ref,  ready_o_dut;

    always #5 clk = ~clk;

    RefModule good1 (
        .clk          (clk),
        .rst          (rst),
        .signed_div_i (signed_div_i),
        .opdata1_i    (opdata1_i),
        .opdata2_i    (opdata2_i),
        .start_i      (start_i),
        .annul_i      (annul_i),
        .result_o     (result_o_ref),
        .ready_o      (ready_o_ref)
    );

    TopModule top_module1 (
        .clk          (clk),
        .rst          (rst),
        .signed_div_i (signed_div_i),
        .opdata1_i    (opdata1_i),
        .opdata2_i    (opdata2_i),
        .start_i      (start_i),
        .annul_i      (annul_i),
        .result_o     (result_o_dut),
        .ready_o      (ready_o_dut)
    );

    wire [64:0] ref_vec = {ready_o_ref, result_o_ref};
    wire [64:0] dut_vec = {ready_o_dut, result_o_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    int errors = 0;
    int samples = 0;
    bit check_en = 0;

    always @(posedge clk, negedge clk) begin
        #4;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: signed=%b op1=%h op2=%h start=%b annul=%b ref=(rdy=%b res=%h) dut=(rdy=%b res=%h)",
                             $time, signed_div_i, opdata1_i, opdata2_i, start_i, annul_i,
                             ready_o_ref, result_o_ref, ready_o_dut, result_o_dut);
                errors++;
            end
        end
    end

    task automatic run_div(
        input logic        is_signed,
        input logic [31:0] a,
        input logic [31:0] b,
        input int          hold_cycles
    );
        int wait_lim;
        begin
            signed_div_i <= is_signed;
            opdata1_i    <= a;
            opdata2_i    <= b;
            start_i      <= 1'b1;
            annul_i      <= 1'b0;
            wait_lim = 0;
            // Wait until reference raises ready_o (34 edges for nonzero, 2 for zero)
            while (!ready_o_ref && wait_lim < 50) begin
                @(posedge clk);
                wait_lim++;
            end
            // Hold start_i=1 for hold_cycles extra cycles
            repeat (hold_cycles) @(posedge clk);
            // Drop start_i=0 to return to idle
            start_i <= 1'b0;
            @(posedge clk);
            @(posedge clk);
        end
    endtask

    initial begin
        rst          <= 1'b1;
        signed_div_i <= 1'b0;
        opdata1_i    <= 32'd0;
        opdata2_i    <= 32'd0;
        start_i      <= 1'b0;
        annul_i      <= 1'b0;

        repeat (2) @(posedge clk);
        check_en <= 1'b1;
        rst <= 1'b0;
        repeat (2) @(posedge clk);

        // Unsigned divisions
        run_div(1'b0, 32'd100,       32'd7,        0);
        run_div(1'b0, 32'd0,         32'd15,       1);
        run_div(1'b0, 32'hFFFF_FFFF, 32'd1,        2);
        run_div(1'b0, 32'hFFFF_FFFF, 32'hFFFF_FFFF,0);
        run_div(1'b0, 32'h8000_0000, 32'd3,        0);
        run_div(1'b0, 32'd13,        32'd100,      0);
        run_div(1'b0, 32'hFFFF_FFFE, 32'hFFFF_FFFF,0);

        // Signed divisions: all 4 sign combos + corner cases
        run_div(1'b1, 32'd100,        32'd7,         0); // (+, +)
        run_div(1'b1, 32'd100,       -32'd7,         1); // (+, -)
        run_div(1'b1,-32'd100,        32'd7,         0); // (-, +)
        run_div(1'b1,-32'd100,       -32'd7,         2); // (-, -)
        run_div(1'b1,-32'd21,         32'd7,         0); // exact negative
        run_div(1'b1, 32'h8000_0000,  32'd3,         0); // INT_MIN / 3
        run_div(1'b1, 32'h8000_0000,  32'd1,         0); // INT_MIN / 1
        run_div(1'b1, 32'h8000_0000,  32'hFFFF_FFFF, 0); // INT_MIN / -1
        run_div(1'b1, 32'h8000_0000,  32'h8000_0000, 0); // INT_MIN / INT_MIN
        run_div(1'b1, 32'h7FFF_FFFF,  32'h8000_0000, 0); // INT_MAX / INT_MIN

        // Division by zero (unsigned and signed)
        run_div(1'b0, 32'd12345,      32'd0,         0);
        run_div(1'b1,-32'd12345,      32'd0,         2);

        // Test dropping start_i right before the 34th edge (result discarded)
        signed_div_i <= 1'b0;
        opdata1_i    <= 32'd999;
        opdata2_i    <= 32'd11;
        start_i      <= 1'b1;
        annul_i      <= 1'b0;
        repeat (34) @(posedge clk);
        start_i      <= 1'b0; // sampled as 0 on the edge in DIV_END
        repeat (4) @(posedge clk);

        // Test annul_i mid-calculation (at cycle 10)
        signed_div_i <= 1'b1;
        opdata1_i    <= 32'd5000;
        opdata2_i    <= 32'd17;
        start_i      <= 1'b1;
        annul_i      <= 1'b0;
        repeat (10) @(posedge clk);
        annul_i      <= 1'b1;
        start_i      <= 1'b0;
        @(posedge clk);
        annul_i      <= 1'b0;
        repeat (5) @(posedge clk);
        // Fresh division after annul
        run_div(1'b0, 32'd777, 32'd10, 0);

        // Test reset mid-calculation
        signed_div_i <= 1'b0;
        opdata1_i    <= 32'h1234_5678;
        opdata2_i    <= 32'h0000_0013;
        start_i      <= 1'b1;
        annul_i      <= 1'b0;
        repeat (15) @(posedge clk);
        rst          <= 1'b1;
        start_i      <= 1'b0;
        repeat (2) @(posedge clk);
        rst          <= 1'b0;
        repeat (2) @(posedge clk);

        // Randomized divisions
        repeat (20) begin
            run_div($urandom_range(0, 1), $urandom, $urandom, $urandom_range(0, 2));
        end

        @(posedge clk);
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
