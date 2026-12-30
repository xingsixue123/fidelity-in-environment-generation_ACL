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

    logic [31:0] SrcA;
    logic [31:0] SrcB;
    logic [3:0]  Operation;

    wire [31:0] ALUResult_ref;
    wire [31:0] ALUResult_dut;

    RefModule good1 (
        .SrcA      (SrcA),
        .SrcB      (SrcB),
        .Operation (Operation),
        .ALUResult (ALUResult_ref)
    );

    TopModule top_module1 (
        .SrcA      (SrcA),
        .SrcB      (SrcB),
        .Operation (Operation),
        .ALUResult (ALUResult_dut)
    );

    wire tb_match = (ALUResult_ref === (ALUResult_ref ^ ALUResult_dut ^ ALUResult_ref));

    reg [3:0]  DEFINED_OPS [0:14];
    reg [31:0] CORNER_VALS [0:9];

    integer op_i, a_i, b_i, seed;

    initial begin
        DEFINED_OPS[0]  = 4'b0000; DEFINED_OPS[1]  = 4'b0001; DEFINED_OPS[2]  = 4'b0010; DEFINED_OPS[3]  = 4'b0011;
        DEFINED_OPS[4]  = 4'b0100; DEFINED_OPS[5]  = 4'b0101; DEFINED_OPS[6]  = 4'b0110; DEFINED_OPS[7]  = 4'b0111;
        DEFINED_OPS[8]  = 4'b1000; DEFINED_OPS[9]  = 4'b1001; DEFINED_OPS[10] = 4'b1010;
        DEFINED_OPS[11] = 4'b1100; DEFINED_OPS[12] = 4'b1101; DEFINED_OPS[13] = 4'b1110; DEFINED_OPS[14] = 4'b1111;

        CORNER_VALS[0] = 32'h0000_0000;
        CORNER_VALS[1] = 32'h0000_0001;
        CORNER_VALS[2] = 32'h0000_001F;
        CORNER_VALS[3] = 32'h0000_0020;
        CORNER_VALS[4] = 32'h0000_0023;
        CORNER_VALS[5] = 32'h7FFF_FFFF;
        CORNER_VALS[6] = 32'h8000_0000;
        CORNER_VALS[7] = 32'h8000_0001;
        CORNER_VALS[8] = 32'hFFFF_FFFE;
        CORNER_VALS[9] = 32'hFFFF_FFFF;

        seed = 32'h2468_1357;
        SrcA = 32'd0;
        SrcB = 32'd0;
        Operation = 4'b0000;

        // Exhaustive corner pairs across all 15 defined operations
        for (op_i = 0; op_i < 15; op_i = op_i + 1) begin
            for (a_i = 0; a_i < 10; a_i = a_i + 1) begin
                for (b_i = 0; b_i < 10; b_i = b_i + 1) begin
                    @(posedge clk);
                    Operation <= DEFINED_OPS[op_i];
                    SrcA      <= CORNER_VALS[a_i];
                    SrcB      <= CORNER_VALS[b_i];
                end
            end
        end

        // Sweep all 32 shift amounts for SLL, SRL, SRA on positive and negative SrcA
        for (a_i = 0; a_i < 32; a_i = a_i + 1) begin
            @(posedge clk); Operation <= 4'b0100; SrcA <= 32'hA5A5_5A5A; SrcB <= {27'h5555555, a_i[4:0]};
            @(posedge clk); Operation <= 4'b0101; SrcA <= 32'hA5A5_5A5A; SrcB <= {27'h7FFFFFF, a_i[4:0]};
            @(posedge clk); Operation <= 4'b0111; SrcA <= 32'hA5A5_5A5A; SrcB <= {27'h1234567, a_i[4:0]};
            @(posedge clk); Operation <= 4'b0111; SrcA <= 32'h5A5A_A5A5; SrcB <= {27'h0000001, a_i[4:0]};
        end

        // Randomized stress across all 15 defined operations
        repeat (1000) begin
            @(posedge clk);
            Operation <= DEFINED_OPS[($unsigned($random(seed))) % 15];
            SrcA      <= $random(seed);
            SrcB      <= $random(seed);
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
