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

    logic        rst;
    logic        signed_div_i;
    logic [31:0] opdata1_i;
    logic [31:0] opdata2_i;
    logic        start_i;
    logic        annul_i;

    wire [63:0] result_o_ref;
    wire        ready_o_ref;
    wire [63:0] result_o_dut;
    wire        ready_o_dut;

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

    integer seed, k;

    task automatic run_div(
        input        is_signed,
        input [31:0] op1,
        input [31:0] op2,
        input int    hold_cycles
    );
        begin
            @(posedge clk);
            signed_div_i <= is_signed;
            opdata1_i    <= op1;
            opdata2_i    <= op2;
            start_i      <= 1'b1;
            annul_i      <= 1'b0;

            if (op2 == 32'd0) begin
                repeat (2 + hold_cycles) @(posedge clk);
            end else begin
                repeat (34 + hold_cycles) @(posedge clk);
            end
            start_i <= 1'b0;
            @(posedge clk);
            @(posedge clk);
        end
    endtask

    initial begin
        seed = 32'h7777_1234;
        rst = 1'b1;
        signed_div_i = 1'b0;
        opdata1_i = 32'd0;
        opdata2_i = 32'd0;
        start_i = 1'b0;
        annul_i = 1'b0;

        // Startup reset
        repeat (2) @(posedge clk);
        rst <= 1'b0;
        repeat (2) @(posedge clk);

        // Directed unsigned divisions
        run_div(1'b0, 32'd100,       32'd7,         1);
        run_div(1'b0, 32'd0,         32'd5,         2);
        run_div(1'b0, 32'd5,         32'd100,       1);
        run_div(1'b0, 32'hFFFF_FFFF, 32'd1,         1);
        run_div(1'b0, 32'hFFFF_FFFF, 32'hFFFF_FFFF, 1);
        run_div(1'b0, 32'hFFFF_FFFF, 32'd3,         3);
        run_div(1'b0, 32'h8000_0000, 32'h8000_0000, 1);
        run_div(1'b0, 32'h8000_0000, 32'd3,         1);

        // Directed signed divisions (all 4 sign quadrants + INT_MIN corners)
        run_div(1'b1, 32'd13,         32'd5,          1);  // + / +
        run_div(1'b1, 32'd13,        -32'd5,          1);  // + / -
        run_div(1'b1, -32'd13,        32'd5,          2);  // - / +
        run_div(1'b1, -32'd13,       -32'd5,          1);  // - / -
        run_div(1'b1, -32'd10,        32'd5,          1);  // exact negative division, rem = 0
        run_div(1'b1, 32'd0,         -32'd7,          1);  // 0 / -
        run_div(1'b1, 32'h8000_0000,  32'd1,          1);  // INT_MIN / 1
        run_div(1'b1, 32'h8000_0000,  32'hFFFF_FFFF,  1);  // INT_MIN / -1
        run_div(1'b1, 32'h8000_0000,  32'd3,          1);  // INT_MIN / 3
        run_div(1'b1, 32'h8000_0000,  32'h8000_0000,  1);  // INT_MIN / INT_MIN
        run_div(1'b1, 32'h7FFF_FFFF,  32'h8000_0000,  1);  // INT_MAX / INT_MIN

        // Divide by zero (unsigned and signed, holding start_i for multiple cycles)
        run_div(1'b0, 32'd12345,      32'd0,          3);
        run_div(1'b1, -32'd999,       32'd0,          2);

        // Test start_i = 1 with annul_i = 1 in idle (must NOT start)
        @(posedge clk);
        signed_div_i <= 1'b0; opdata1_i <= 32'd50; opdata2_i <= 32'd3; start_i <= 1'b1; annul_i <= 1'b1;
        repeat (5) @(posedge clk);
        start_i <= 1'b0; annul_i <= 1'b0;
        repeat (2) @(posedge clk);

        // Test annul_i mid-calculation (after 10 cycles) then immediate restart
        @(posedge clk);
        signed_div_i <= 1'b1; opdata1_i <= -32'd1000; opdata2_i <= 32'd7; start_i <= 1'b1; annul_i <= 1'b0;
        repeat (10) @(posedge clk);
        annul_i <= 1'b1;
        @(posedge clk);
        annul_i <= 1'b0; start_i <= 1'b0;
        repeat (3) @(posedge clk);
        run_div(1'b0, 32'd77, 32'd9, 1);

        // Test annul_i right at cnt==32 (33rd rising edge after start)
        @(posedge clk);
        signed_div_i <= 1'b0; opdata1_i <= 32'd500; opdata2_i <= 32'd11; start_i <= 1'b1; annul_i <= 1'b0;
        repeat (33) @(posedge clk);
        annul_i <= 1'b1;
        @(posedge clk);
        annul_i <= 1'b0; start_i <= 1'b0;
        repeat (3) @(posedge clk);

        // Test dropping start_i before the edge where ready_o would rise (result discarded)
        @(posedge clk);
        signed_div_i <= 1'b0; opdata1_i <= 32'd250; opdata2_i <= 32'd13; start_i <= 1'b1; annul_i <= 1'b0;
        repeat (34) @(posedge clk);
        start_i <= 1'b0; // sampled as 0 on the 34th edge after start (DivEnd) -> discard
        repeat (4) @(posedge clk);

        // Test mid-operation synchronous-safe reset (asserted 2ps before posedge, after negedge sample)
        @(posedge clk);
        signed_div_i <= 1'b0; opdata1_i <= 32'd999; opdata2_i <= 32'd17; start_i <= 1'b1; annul_i <= 1'b0;
        repeat (15) @(posedge clk);
        @(negedge clk); #3;
        rst = 1'b1;
        @(posedge clk);
        start_i <= 1'b0;
        @(posedge clk);
        rst <= 1'b0;
        repeat (3) @(posedge clk);

        // Random divisions
        for (k = 0; k < 20; k = k + 1) begin
            run_div(
                ($unsigned($random(seed))) & 1'b1,
                $random(seed),
                (($unsigned($random(seed))) % 10 == 0) ? 32'd0 : $random(seed),
                1 + (($unsigned($random(seed))) % 3)
            );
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
