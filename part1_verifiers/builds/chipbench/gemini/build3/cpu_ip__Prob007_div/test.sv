`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    logic        rst;
    logic        signed_div_i;
    logic [31:0] opdata1_i;
    logic [31:0] opdata2_i;
    logic        start_i;
    logic        annul_i;

    wire [63:0] result_o_ref, result_o_dut;
    wire        ready_o_ref,  ready_o_dut;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire [64:0] ref_vec = {result_o_ref, ready_o_ref};
    wire [64:0] dut_vec = {result_o_dut, ready_o_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    always @(posedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: start=%b annul=%b sgn=%b a=%h b=%h | ref=(rdy=%b,res=%h) dut=(rdy=%b,res=%h)",
                             $time, start_i, annul_i, signed_div_i, opdata1_i, opdata2_i,
                             ready_o_ref, result_o_ref, ready_o_dut, result_o_dut);
                errors++;
            end
        end
    end

    task automatic run_div(
        input logic        sgn,
        input logic [31:0] a,
        input logic [31:0] b,
        input int          hold_cycles
    );
        begin
            signed_div_i <= sgn;
            opdata1_i    <= a;
            opdata2_i    <= b;
            start_i      <= 1'b1;
            annul_i      <= 1'b0;
            // Wait until ref asserts ready_o (2 edges for div0, 34 edges for normal)
            @(posedge clk);
            while (ready_o_ref !== 1'b1) begin
                @(posedge clk);
            end
            // Hold start_i=1 for hold_cycles extra clocks to verify ready_o & result_o hold
            repeat (hold_cycles) @(posedge clk);
            // Drop start_i -> returns to idle on next edge
            start_i <= 1'b0;
            @(posedge clk);
            @(posedge clk);
        end
    endtask

    integer i, seed;

    initial begin
        rst          <= 1'b1;
        signed_div_i <= 1'b0;
        opdata1_i    <= 32'd0;
        opdata2_i    <= 32'd0;
        start_i      <= 1'b0;
        annul_i      <= 1'b0;

        // Sync-safe initial reset across 2 rising edges
        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst <= 1'b0;
        @(posedge clk);

        // Unsigned division corner cases
        run_div(1'b0, 32'd100,        32'd7,         2);
        run_div(1'b0, 32'd0,          32'd12345,     1);
        run_div(1'b0, 32'd5,          32'd10,        1);
        run_div(1'b0, 32'hFFFF_FFFF,  32'd1,         2);
        run_div(1'b0, 32'hFFFF_FFFF,  32'hFFFF_FFFF, 1);
        run_div(1'b0, 32'h8000_0000,  32'd3,         1);
        run_div(1'b0, 32'hDEAD_BEEF,  32'h0000_1234, 1);

        // Signed division: all 4 sign combinations + corners
        run_div(1'b1, 32'd100,        32'd7,         1); // + / +
        run_div(1'b1, 32'd100,        -32'sd7,       2); // + / -
        run_div(1'b1, -32'sd100,      32'd7,         1); // - / +
        run_div(1'b1, -32'sd100,      -32'sd7,       2); // - / -
        run_div(1'b1, -32'sd100,      32'd10,        1); // exact - / + (rem 0)
        run_div(1'b1, 32'd100,        -32'sd10,      1); // exact + / - (rem 0)
        run_div(1'b1, 32'h8000_0000,  32'd2,         1); // INT_MIN / 2
        run_div(1'b1, 32'h8000_0000,  -32'sd2,       1); // INT_MIN / -2
        run_div(1'b1, 32'h8000_0000,  32'hFFFF_FFFF, 1); // INT_MIN / -1
        run_div(1'b1, 32'h7FFF_FFFF,  32'h8000_0000, 1); // INT_MAX / INT_MIN
        run_div(1'b1, 32'd0,          -32'sd5,       1); // 0 / -5

        // Divide by zero (unsigned and signed)
        run_div(1'b0, 32'd12345,      32'd0,         2);
        run_div(1'b1, -32'sd999,      32'd0,         1);
        run_div(1'b0, 32'd0,          32'd0,         1);

        // Cancel mid-calculation using annul_i at cycle 10, then start fresh division
        signed_div_i <= 1'b0;
        opdata1_i    <= 32'd987654;
        opdata2_i    <= 32'd123;
        start_i      <= 1'b1;
        annul_i      <= 1'b0;
        repeat (10) @(posedge clk);
        annul_i <= 1'b1;
        @(posedge clk);
        annul_i <= 1'b0;
        start_i <= 1'b0;
        repeat (3) @(posedge clk);
        run_div(1'b0, 32'd555, 32'd11, 1);

        // Drop start_i just before the 34th rising edge (edge where result would appear)
        signed_div_i <= 1'b1;
        opdata1_i    <= -32'sd777;
        opdata2_i    <= 32'd19;
        start_i      <= 1'b1;
        annul_i      <= 1'b0;
        repeat (34) @(posedge clk);
        start_i      <= 1'b0; // sampled 0 at edge 34 -> result discarded, returns to idle
        repeat (4) @(posedge clk);
        run_div(1'b1, -32'sd777, 32'd19, 1);

        // Mid-calculation sync-safe reset
        signed_div_i <= 1'b0;
        opdata1_i    <= 32'h1234_5678;
        opdata2_i    <= 32'd17;
        start_i      <= 1'b1;
        annul_i      <= 1'b0;
        repeat (15) @(posedge clk);
        check_en <= 1'b0;
        rst      <= 1'b1;
        start_i  <= 1'b0;
        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst <= 1'b0;
        @(posedge clk);

        // Randomized divisions (signed and unsigned)
        seed = 32'h7777_8888;
        for (i = 0; i < 20; i = i + 1) begin
            run_div((i & 1), $random(seed), ($random(seed) | 32'd1), (i % 3));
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
