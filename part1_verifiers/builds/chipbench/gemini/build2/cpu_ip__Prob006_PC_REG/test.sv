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
    logic [5:0]  stall;
    logic        flush;
    logic [31:0] new_pc;
    logic        branch_flag_i;
    logic [31:0] branch_target_address_i;
    logic        mask_pc;

    wire [31:0] pc_ref;
    wire        ce_ref;
    wire [31:0] pc_dut;
    wire        ce_dut;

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

    wire ce_match = (ce_ref === (ce_ref ^ ce_dut ^ ce_ref));
    wire pc_match = mask_pc ? 1'b1 : (pc_ref === (pc_ref ^ pc_dut ^ pc_ref));
    wire tb_match = ce_match && pc_match;

    integer seed;

    initial begin
        seed = 32'h0060_1234;
        rst = 1'b1;
        stall = 6'b000000;
        flush = 1'b0;
        new_pc = 32'd0;
        branch_flag_i = 1'b0;
        branch_target_address_i = 32'd0;
        mask_pc = 1'b0;

        // Hold reset for 2 rising edges
        @(posedge clk);
        @(posedge clk);
        rst <= 1'b0;

        // First cycle after rst=0: ce rises 0->1, pc stays 0
        // Next cycles: pc advances by 4
        repeat (5) @(posedge clk);

        // Test synchronous ce: assert rst at negedge, verify ce stays 1 until posedge
        @(negedge clk);
        rst <= 1'b1;
        @(posedge clk);
        mask_pc <= 1'b1; // allow either OpenMIPS (pc holds/updates until ce==0) or immediate rst clear on this 1 cycle
        @(posedge clk);
        mask_pc <= 1'b0; // now ce==0 was sampled, pc MUST be 0
        rst <= 1'b0;
        // On next posedge: ce rises 0->1, pc MUST still be 0
        repeat (4) @(posedge clk);

        // Test stall[0] = 1 holds pc (both without and with branch_flag_i)
        @(posedge clk); stall <= 6'b000001; branch_flag_i <= 1'b0;
        @(posedge clk); stall <= 6'b000001; branch_flag_i <= 1'b1; branch_target_address_i <= 32'h1000_0040;
        @(posedge clk); stall <= 6'b000000; branch_flag_i <= 1'b0;

        // Test stall[5:1] != 0 with stall[0] == 0 does NOT stall pc
        @(posedge clk); stall <= 6'b111110; branch_flag_i <= 1'b0;
        @(posedge clk); stall <= 6'b111110; branch_flag_i <= 1'b1; branch_target_address_i <= 32'h0000_0200;
        @(posedge clk); stall <= 6'b000000; branch_flag_i <= 1'b0;

        // Test flush overrides stall[0]=1 and branch_flag_i=1
        @(posedge clk); flush <= 1'b1; new_pc <= 32'h0000_0040; stall <= 6'b111111; branch_flag_i <= 1'b1; branch_target_address_i <= 32'hDEAD_BEEF;
        @(posedge clk); flush <= 1'b1; new_pc <= 32'hFFFF_FFFC; stall <= 6'b000000; branch_flag_i <= 1'b0;
        @(posedge clk); flush <= 1'b0; // pc wraps around 0xFFFF_FFFC + 4 = 0
        repeat (3) @(posedge clk);

        // Test branch when stall[0] == 0 and flush == 0
        @(posedge clk); branch_flag_i <= 1'b1; branch_target_address_i <= 32'hABCD_1234;
        @(posedge clk); branch_flag_i <= 1'b0;
        repeat (3) @(posedge clk);

        // Randomized stress (without random mid-run rst to avoid ambiguity; test mid-run rst explicitly once more)
        repeat (300) begin
            @(posedge clk);
            stall                   <= $random(seed);
            flush                   <= (($unsigned($random(seed))) % 8) == 0;
            new_pc                  <= $random(seed);
            branch_flag_i           <= (($unsigned($random(seed))) % 4) == 0;
            branch_target_address_i <= $random(seed);
        end

        // Final mid-run reset check
        @(posedge clk);
        rst <= 1'b1; flush <= 1'b0; stall <= 6'b0; branch_flag_i <= 1'b0;
        @(posedge clk);
        mask_pc <= 1'b1;
        @(posedge clk);
        mask_pc <= 1'b0;
        rst <= 1'b0;
        repeat (5) @(posedge clk);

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
        #1000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
