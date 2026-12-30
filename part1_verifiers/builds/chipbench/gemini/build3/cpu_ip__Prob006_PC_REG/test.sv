`timescale 1ps/1ps

module tb;

    reg clk = 1'b0;
    always #5 clk = ~clk;

    logic        rst;
    logic [5:0]  stall;
    logic        flush;
    logic [31:0] new_pc;
    logic        branch_flag_i;
    logic [31:0] branch_target_address_i;

    wire [31:0] pc_ref, pc_dut;
    wire        ce_ref, ce_dut;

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

    int errors = 0;
    int samples = 0;
    bit check_en = 1'b0;

    wire [32:0] ref_vec = {pc_ref, ce_ref};
    wire [32:0] dut_vec = {pc_dut, ce_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    always @(posedge clk or negedge clk) begin
        #1;
        if (check_en) begin
            samples++;
            if (!tb_match) begin
                if (errors < 10)
                    $display("Mismatch at time %0t: rst=%b stall=%b flush=%b br=%b | ref=(pc=%h,ce=%b) dut=(pc=%h,ce=%b)",
                             $time, rst, stall, flush, branch_flag_i, pc_ref, ce_ref, pc_dut, ce_dut);
                errors++;
            end
        end
    end

    integer i, seed;

    initial begin
        rst <= 1'b1;
        stall <= 6'b000000;
        flush <= 1'b0;
        new_pc <= 32'h00000000;
        branch_flag_i <= 1'b0;
        branch_target_address_i <= 32'h00000000;

        // Hold reset for 2 rising edges so ce=0 then pc=0
        @(posedge clk);
        check_en <= 1'b1;
        @(posedge clk);
        rst <= 1'b0;

        // Edge after rst=0: ce rises to 1, pc stays 0 (since ce was 0 before edge)
        @(posedge clk);
        // Normal increment: 4, 8, 12, 16
        repeat (4) @(posedge clk);

        // Non-zero stall[5:1] with stall[0]==0 must NOT stall
        stall <= 6'b111110;
        repeat (3) @(posedge clk);

        // Stall with stall[0]==1: PC holds, branch ignored
        stall <= 6'b000001;
        branch_flag_i <= 1'b1;
        branch_target_address_i <= 32'hAAAA_0000;
        repeat (3) @(posedge clk);

        // Flush overrides stall[0]==1 and branch_flag_i==1
        flush <= 1'b1;
        new_pc <= 32'h1234_5678;
        @(posedge clk);
        flush <= 1'b0;
        branch_flag_i <= 1'b0;
        stall <= 6'b000000;
        repeat (2) @(posedge clk);

        // Branch taken when stall[0]==0 and flush==0
        branch_flag_i <= 1'b1;
        branch_target_address_i <= 32'hDEAD_BEE0;
        @(posedge clk);
        branch_flag_i <= 1'b0;
        repeat (2) @(posedge clk);

        // Branch taken with stall[5:1] != 0 and stall[0] == 0
        stall <= 6'b101010;
        branch_flag_i <= 1'b1;
        branch_target_address_i <= 32'h0000_0100;
        @(posedge clk);
        stall <= 6'b000000;
        branch_flag_i <= 1'b0;
        @(posedge clk);

        // Synchronous reset check: assert rst at negedge clk; ce must NOT drop until posedge clk
        @(negedge clk);
        rst <= 1'b1;
        @(posedge clk); // ce becomes 0; pc updates normally on this edge
        @(posedge clk); // ce was 0 -> pc clears to 0
        rst <= 1'b0;
        @(posedge clk); // ce becomes 1; pc stays 0
        repeat (3) @(posedge clk);

        // PC wraparound test
        flush <= 1'b1;
        new_pc <= 32'hFFFF_FFFC;
        @(posedge clk);
        flush <= 1'b0;
        repeat (3) @(posedge clk);

        // Randomized stress
        seed = 32'h55AA_1234;
        for (i = 0; i < 300; i = i + 1) begin
            @(posedge clk);
            rst                     <= (({$random(seed)} % 40) == 0);
            stall                   <= $random(seed);
            flush                   <= (({$random(seed)} % 8) == 0);
            new_pc                  <= $random(seed);
            branch_flag_i           <= (({$random(seed)} % 4) == 0);
            branch_target_address_i <= $random(seed);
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
