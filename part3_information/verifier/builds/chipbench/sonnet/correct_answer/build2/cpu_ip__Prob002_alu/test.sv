`timescale 1ns/1ps
// Testbench for the combinational 32-bit ALU. Operation 4'b1011 (not defined by the prompt) is never applied.
// Per cycle (relative to posedge): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg [31:0] SrcA;
    reg [31:0] SrcB;
    reg [3:0]  Operation;
    wire [31:0] y_ref, y_dut;

    RefModule ref_i (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(y_ref));
    TopModule dut_i (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(y_dut));

    integer errors  = 0;
    integer samples = 0;

    task automatic check;
        begin
            samples = samples + 1;
            if (y_ref !== y_dut) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t op=%b A=%h B=%h ref=%h dut=%h", $time, Operation, SrcA, SrcB, y_ref, y_dut);
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    // deterministic private PRNG (xorshift32)
    reg [31:0] rs = 32'h2545F491;
    function automatic [31:0] rnd();
        begin
            rs = rs ^ (rs << 13);
            rs = rs ^ (rs >> 17);
            rs = rs ^ (rs << 5);
            rnd = rs;
        end
    endfunction

    task automatic apply(input [3:0] op, input [31:0] a, input [31:0] b);
        begin
            @(posedge clk); #3;
            Operation = op; SrcA = a; SrcB = b;
        end
    endtask

    reg [31:0] vals [0:15];
    reg [3:0]  ops  [0:14];
    integer i, j, k, s;
    reg [31:0] r1, r2;
    initial begin
        // inputs start as X and get their first value at t=1, so that any `always @(*)` block is triggered at least once
        #1; SrcA = 32'd0; SrcB = 32'd0; Operation = 4'd0;
        vals[0]  = 32'h00000000; vals[1]  = 32'h00000001; vals[2]  = 32'h00000002; vals[3]  = 32'h00000003;
        vals[4]  = 32'h7FFFFFFF; vals[5]  = 32'h80000000; vals[6]  = 32'h80000001; vals[7]  = 32'hFFFFFFFF;
        vals[8]  = 32'hFFFFFFFE; vals[9]  = 32'h0000FFFF; vals[10] = 32'hFFFF0000; vals[11] = 32'h55555555;
        vals[12] = 32'hAAAAAAAA; vals[13] = 32'h12345678; vals[14] = 32'hDEADBEEF; vals[15] = 32'h0000001F;
        ops[0]=4'b0000; ops[1]=4'b0001; ops[2]=4'b0010; ops[3]=4'b0011; ops[4]=4'b0100; ops[5]=4'b0101;
        ops[6]=4'b0110; ops[7]=4'b0111; ops[8]=4'b1000; ops[9]=4'b1001; ops[10]=4'b1010; ops[11]=4'b1100;
        ops[12]=4'b1101; ops[13]=4'b1110; ops[14]=4'b1111;

        // all corner-value pairs for every defined operation
        for (k = 0; k < 15; k = k + 1)
            for (i = 0; i < 16; i = i + 1)
                for (j = 0; j < 16; j = j + 1)
                    apply(ops[k], vals[i], vals[j]);

        // shifts: all 32 amounts, upper bits of SrcB set/clear (only SrcB[4:0] may matter)
        for (k = 0; k < 15; k = k + 1) begin
            if (ops[k] == 4'b0100 || ops[k] == 4'b0101 || ops[k] == 4'b0111) begin
                for (s = 0; s < 32; s = s + 1)
                    for (i = 0; i < 8; i = i + 1) begin
                        apply(ops[k], vals[i + 4], {27'd0, s[4:0]});
                        apply(ops[k], vals[i + 4], {27'h7FFFFFF, s[4:0]});
                        apply(ops[k], vals[i + 4], {rnd() & 32'hFFFFFFE0} | s);
                    end
            end
        end

        // equal / adjacent operands for comparisons
        for (i = 0; i < 400; i = i + 1) begin
            r1 = rnd();
            for (k = 0; k < 15; k = k + 1) begin
                apply(ops[k], r1, r1);
                apply(ops[k], r1, r1 + 32'd1);
                apply(ops[k], r1 + 32'd1, r1);
                apply(ops[k], r1, ~r1);
            end
        end

        // random
        for (i = 0; i < 6000; i = i + 1) begin
            r1 = rnd(); r2 = rnd();
            if (i % 5 == 1) r1 = {r1[31], 31'd0} | (r1 & 32'h0000000F);   // sparse values
            if (i % 5 == 2) r2 = {{16{r2[0]}}, r2[15:0]};                   // sign-extended 16 bit
            apply(ops[i % 15], r1, r2);
            apply(ops[(i * 7 + 3) % 15], r1, r2);
        end
        @(posedge clk); #3;
        @(posedge clk); #3;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
