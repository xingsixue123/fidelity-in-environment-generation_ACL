`timescale 1ns/1ps
// Combinational ALU control decoder. Two vectors per clock period (inputs change 1ns after posedge / 1ns after negedge);
// output compared 1ns and 2ns after each change and at posedge+4 / posedge+9. All 4096 input combinations are covered
// (several times, in different orders), plus random back-to-back transitions.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg  [1:0] ALUOp;
    reg  [6:0] Funct7;
    reg  [2:0] Funct3;
    wire [3:0] op_ref, op_dut;

    RefModule ref_i (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(op_ref));
    TopModule dut_i (.ALUOp(ALUOp), .Funct7(Funct7), .Funct3(Funct3), .Operation(op_dut));

    integer errors = 0, samples = 0;
    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if (op_ref !== op_dut) begin
                errors = errors + 1;
                if (errors <= 5) $display("MISMATCH t=%0t tag=%0d ALUOp=%b Funct3=%b Funct7=%b ref=%b dut=%b", $time, tag, ALUOp, Funct3, Funct7, op_ref, op_dut);
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    reg phase = 0;
    task automatic vec(input [1:0] a, input [2:0] f3, input [6:0] f7);
        begin
            if (!phase) begin @(posedge clk); end else begin @(negedge clk); end
            phase = ~phase;
            #1 ALUOp = a; Funct3 = f3; Funct7 = f7;
            #1 check(3);
            #1 check(4);
        end
    endtask

    integer i, k;
    reg [11:0] v;
    reg [6:0] f7r;
    reg [6:0] f7c [0:7];
    initial begin
        f7c[0] = 7'b0000000; f7c[1] = 7'b0100000; f7c[2] = 7'b0000001; f7c[3] = 7'b0100001;
        f7c[4] = 7'b1000000; f7c[5] = 7'b0000010; f7c[6] = 7'b1111111; f7c[7] = 7'b0110000;
        ALUOp = 2'b10; Funct3 = 0; Funct7 = 0;
        @(posedge clk);
        // 1) exhaustive ascending
        for (i = 0; i < 4096; i = i + 1) begin v = i; vec(v[11:10], v[9:7], v[6:0]); end
        // 2) exhaustive descending
        for (i = 4095; i >= 0; i = i - 1) begin v = i; vec(v[11:10], v[9:7], v[6:0]); end
        // 3) exhaustive in a scrambled order (multiplicative stride, coprime with 4096)
        for (i = 0; i < 4096; i = i + 1) begin v = (i * 2749 + 17) & 12'hFFF; vec(v[11:10], v[9:7], v[6:0]); end
        // 4) ordering with ALUOp as the slowest/fastest-changing field
        for (i = 0; i < 4096; i = i + 1) begin v = i; vec(v[1:0], v[4:2], v[11:5]); end
        // 5) each Funct7 corner for every ALUOp/Funct3 combination, in interleaved order
        for (k = 0; k < 8; k = k + 1)
            for (i = 0; i < 32; i = i + 1) begin v = i; vec(v[4:3], v[2:0], f7c[k]); end
        // 6) random back-to-back transitions
        for (i = 0; i < 20000; i = i + 1) begin
            f7r = ($urandom % 3 == 0) ? f7c[$urandom % 8] : $urandom;
            vec($urandom, $urandom, f7r);
        end
        @(posedge clk); #3;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #1000000000; $display("TIMEOUT"); $finish; end
endmodule
