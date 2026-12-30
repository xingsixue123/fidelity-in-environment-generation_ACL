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

    logic [8:0]  Cur_PC;
    logic [31:0] Imm;
    logic        JalrSel;
    logic        Branch;
    logic [31:0] AluResult;

    wire [31:0] PC_Imm_ref, PC_Four_ref, BrPC_ref;
    wire        PcSel_ref;
    wire [31:0] PC_Imm_dut, PC_Four_dut, BrPC_dut;
    wire        PcSel_dut;

    RefModule good1 (
        .Cur_PC    (Cur_PC),
        .Imm       (Imm),
        .JalrSel   (JalrSel),
        .Branch    (Branch),
        .AluResult (AluResult),
        .PC_Imm    (PC_Imm_ref),
        .PC_Four   (PC_Four_ref),
        .BrPC      (BrPC_ref),
        .PcSel     (PcSel_ref)
    );

    TopModule top_module1 (
        .Cur_PC    (Cur_PC),
        .Imm       (Imm),
        .JalrSel   (JalrSel),
        .Branch    (Branch),
        .AluResult (AluResult),
        .PC_Imm    (PC_Imm_dut),
        .PC_Four   (PC_Four_dut),
        .BrPC      (BrPC_dut),
        .PcSel     (PcSel_dut)
    );

    wire [96:0] ref_vec = {PC_Imm_ref, PC_Four_ref, BrPC_ref, PcSel_ref};
    wire [96:0] dut_vec = {PC_Imm_dut, PC_Four_dut, BrPC_dut, PcSel_dut};
    wire tb_match = (ref_vec === (ref_vec ^ dut_vec ^ ref_vec));

    integer i, seed;

    initial begin
        seed = 32'h9876_5432;
        Cur_PC = 9'd0; Imm = 32'd0; JalrSel = 1'b0; Branch = 1'b0; AluResult = 32'd0;

        // Directed tests covering all 8 control combinations and MSB/zero-extend/sign corners
        for (i = 0; i < 8; i = i + 1) begin
            @(posedge clk);
            Cur_PC    <= 9'h1FC; // MSB=1 to catch sign-extension bugs
            Imm       <= 32'hFFFF_FFF0; // negative immediate
            JalrSel   <= i[2];
            Branch    <= i[1];
            AluResult <= {31'h5555_5555, i[0]}; // upper bits non-zero even when [0]==0

            @(posedge clk);
            Cur_PC    <= 9'h1FF;
            Imm       <= 32'h0000_0004;
            JalrSel   <= i[2];
            Branch    <= i[1];
            AluResult <= {31'h0000_0000, i[0]};

            @(posedge clk);
            Cur_PC    <= 9'h000;
            Imm       <= 32'hFFFF_FFFC; // wraparound below 0
            JalrSel   <= i[2];
            Branch    <= i[1];
            AluResult <= {31'h7FFF_FFFF, i[0]};
        end

        // Sweep all 512 Cur_PC values with random Imm and controls
        for (i = 0; i < 512; i = i + 1) begin
            @(posedge clk);
            Cur_PC    <= i[8:0];
            Imm       <= $random(seed);
            JalrSel   <= $random(seed);
            Branch    <= $random(seed);
            AluResult <= $random(seed);
        end

        // Extra random stress
        repeat (500) begin
            @(posedge clk);
            Cur_PC    <= $random(seed);
            Imm       <= $random(seed);
            JalrSel   <= $random(seed);
            Branch    <= $random(seed);
            AluResult <= $random(seed);
        end

        @(negedge clk);
        #2 $finish;
    end

    always @(posedge clk) begin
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
