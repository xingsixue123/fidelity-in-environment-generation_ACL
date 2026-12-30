`timescale 1ns/1ps

// Combinational block: a free-running clock only times stimulus (1 ns after each rising edge) and
// sampling (+0.5, +2, +5.5, +9.5 ns after each rising edge).  Operation 4'b1011 is never applied.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  [31:0] SrcA, SrcB;
    reg  [3:0]  Operation;
    wire [31:0] ALUResult_ref, ALUResult_dut;

    RefModule ref_i (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_ref));
    TopModule dut_i (.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ALUResult_dut));

    integer errors = 0, samples = 0, err_res = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        bad_bits = 1'b0;
        for (int i = 0; i < w; i++)
            if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(ALUResult_ref, ALUResult_dut, 32)) begin e = 1; err_res++; end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // ---------------- stimulus ----------------
    task automatic apply(input [3:0] op, input [31:0] a, input [31:0] b);
        begin @(posedge clk); #1; Operation = op; SrcA = a; SrcB = b; end
    endtask

    reg [31:0] corner [0:15];
    integer seed, o, i, j, k;
    reg [3:0] ops [0:14];
    reg [3:0] op;
    initial begin
        seed = 32'h5eed1;
        corner[0]  = 32'h00000000; corner[1]  = 32'h00000001; corner[2]  = 32'hFFFFFFFF; corner[3]  = 32'h80000000;
        corner[4]  = 32'h7FFFFFFF; corner[5]  = 32'h12345678; corner[6]  = 32'hFFFFFFFE; corner[7]  = 32'h80000001;
        corner[8]  = 32'h0000001F; corner[9]  = 32'h00000020; corner[10] = 32'h00000021; corner[11] = 32'hDEADBEEF;
        corner[12] = 32'hAAAAAAAA; corner[13] = 32'h55555555; corner[14] = 32'h0000FFFF; corner[15] = 32'hFFFF0000;
        ops[0]=4'b0000; ops[1]=4'b0001; ops[2]=4'b0010; ops[3]=4'b0011; ops[4]=4'b0100;
        ops[5]=4'b0101; ops[6]=4'b0110; ops[7]=4'b0111; ops[8]=4'b1000; ops[9]=4'b1001;
        ops[10]=4'b1010; ops[11]=4'b1100; ops[12]=4'b1101; ops[13]=4'b1110; ops[14]=4'b1111;
        SrcA = 0; SrcB = 0; Operation = 4'b0000;
        // all corner pairs x all operations
        for (o = 0; o < 15; o = o + 1)
            for (i = 0; i < 16; i = i + 1)
                for (j = 0; j < 16; j = j + 1)
                    apply(ops[o], corner[i], corner[j]);
        // shifts: every amount 0..31 with random upper bits of SrcB (only [4:0] may matter)
        for (o = 4; o <= 7; o = o + 1)
            for (k = 0; k < 64; k = k + 1) begin
                apply(ops[o], (k & 1) ? 32'h8000_0001 : $random(seed), {$random(seed), 5'b0} | (k % 32));
                apply(ops[o], 32'hF0F0_1234,                            {$random(seed)} & 32'hFFFF_FFE0 | (k % 32));
            end
        // equal / near-equal operands for the comparisons
        for (k = 0; k < 200; k = k + 1) begin
            apply(ops[8 + (k % 7)], corner[k % 16] + (k % 3) - 1, corner[k % 16]);
            apply(ops[8 + (k % 7)], corner[k % 16], corner[k % 16]);
        end
        // random operands, random operations (also back-to-back changes)
        repeat (6000) begin
            op = ops[$unsigned($random(seed)) % 15];
            apply(op, $random(seed), $random(seed));
        end
        // same operands, operation changes only
        for (o = 0; o < 45; o = o + 1) apply(ops[o % 15], 32'hA5C3_0F81, 32'h8000_0003);
        apply(4'b0000, 0, 0);
        apply(4'b0000, 0, 0);
        $finish;
    end

    final begin
        if (err_res) $display("Hint: Output 'ALUResult' has %0d mismatching samples.", err_res);
        else         $display("Hint: Output 'ALUResult' has no mismatches.");
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
