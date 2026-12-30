`timescale 1 ps/1 ps

module tb();
    logic        clk = 0;
    logic        rst;
    logic [5:0]  stall;
    logic        flush;
    logic [31:0] new_pc;
    logic        branch_flag_i;
    logic [31:0] branch_target_address_i;

    logic [31:0] pc_ref, pc_dut;
    logic        ce_ref, ce_dut;

    always #5 clk = ~clk;

    RefModule good1 (
        .clk                     (clk),
        .rst                     (rst),
        .stall                   (stall),
        .flush                   (flush),
        .new_pc                  (new_pc),
        .branch_flag_i           (branch_flag_i),
        .branch_target_address_i (branch_target_address_i),
        .pc                      (pc_ref),
        .ce                      (ce_ref)
    );

    TopModule top_module1 (
        .clk                     (clk),
        .rst                     (rst),
        .stall                   (stall),
        .flush                   (flush),
        .new_pc                  (new_pc),
        .branch_flag_i           (branch_flag_i),
        .branch_target_address_i (branch_target_address_i),
        .pc                      (pc_dut),
        .ce                      (ce_dut)
    );

    wire [32:0] ref_vec = {ce_ref, pc_ref};
    wire [32:0] dut_vec = {ce_dut, pc_dut};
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
                    $display("Mismatch at time %0t: rst=%b stall=%b flush=%b br=%b ref=(ce=%b pc=%h) dut=(ce=%b pc=%h)",
                             $time, rst, stall, flush, branch_flag_i, ce_ref, pc_ref, ce_dut, pc_dut);
                errors++;
            end
        end
    end

    initial begin
        rst <= 1'b1;
        stall <= 6'b0;
        flush <= 1'b0;
        new_pc <= 32'd0;
        branch_flag_i <= 1'b0;
        branch_target_address_i <= 32'd0;

        // Hold reset for 2 cycles so both ce and pc are cleanly reset
        @(posedge clk);
        @(posedge clk);
        check_en <= 1'b1;

        // Release reset: first edge ce->1, pc stays 0; then pc advances by 4
        @(posedge clk);
        rst <= 1'b0;
        repeat (5) @(posedge clk);

        // Stall[0] = 1 holds PC even if branch_flag_i = 1
        stall <= 6'b000001;
        branch_flag_i <= 1'b1;
        branch_target_address_i <= 32'h0000_1234;
        repeat (3) @(posedge clk);

        // Stall[5:1] = 11111, stall[0] = 0 must NOT stall PC -> branch taken!
        stall <= 6'b111110;
        @(posedge clk);
        branch_flag_i <= 1'b0;
        repeat (3) @(posedge clk);

        // Flush overrides stall[0] = 1 and branch_flag_i = 1
        stall <= 6'b000001;
        flush <= 1'b1;
        new_pc <= 32'hABCD_0000;
        branch_flag_i <= 1'b1;
        branch_target_address_i <= 32'h5555_5554;
        @(posedge clk);
        flush <= 1'b0;
        stall <= 6'b000000;
        branch_flag_i <= 1'b0;
        repeat (4) @(posedge clk);

        // Branch without stall
        branch_flag_i <= 1'b1;
        branch_target_address_i <= 32'hFFFF_FFF8;
        @(posedge clk);
        branch_flag_i <= 1'b0;
        // Wrap-around across 32'hFFFF_FFFC -> 0
        repeat (4) @(posedge clk);

        // Mid-run reset (check ce drops on 1st edge, pc clears on next edge)
        rst <= 1'b1;
        flush <= 1'b1;
        new_pc <= 32'h1111_2222;
        @(posedge clk);
        @(posedge clk);
        rst <= 1'b0;
        // Keep flush=1 during first edge after rst=0 while ce is still 0 (pc must stay 0!)
        @(posedge clk);
        flush <= 1'b0;
        repeat (3) @(posedge clk);

        // Randomized stress
        repeat (200) begin
            @(posedge clk);
            rst <= ($urandom_range(0, 39) == 0);
            stall <= $urandom_range(0, 63);
            flush <= ($urandom_range(0, 7) == 0);
            new_pc <= $urandom;
            branch_flag_i <= ($urandom_range(0, 3) == 0);
            branch_target_address_i <= $urandom;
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
