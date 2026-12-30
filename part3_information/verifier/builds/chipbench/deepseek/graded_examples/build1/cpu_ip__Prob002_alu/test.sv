`timescale 1ns/1ps
module tb;
    reg [31:0] SrcA, SrcB;
    reg [3:0] Operation;
    wire [31:0] ref_out, dut_out;
    integer errors = 0, samples = 0, i, j;
    reg [31:0] vals [0:7];

    RefModule refmod(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(ref_out));
    TopModule dut(.SrcA(SrcA), .SrcB(SrcB), .Operation(Operation), .ALUResult(dut_out));

    task check;
        begin
            samples = samples + 1;
            if (dut_out !== ref_out) begin
                if (errors < 5) $display("MISMATCH at %0t: op=%b A=%h B=%h ref=%h dut=%h", $time, Operation, SrcA, SrcB, ref_out, dut_out);
                errors = errors + 1;
            end
        end
    endtask

    initial begin
        vals[0]=0; vals[1]=1; vals[2]=32'hffffffff; vals[3]=32'h80000000;
        vals[4]=32'h7fffffff; vals[5]=32'h12345678; vals[6]=32'hdeadbeef; vals[7]=32'h00000020;
        for (i = 0; i < 16; i = i + 1) begin
            for (j = 0; j < 8; j = j + 1) begin
                Operation = i; SrcA = vals[j]; SrcB = vals[(j+3)&7]; #1; check;
                SrcA = $urandom; SrcB = $urandom; #1; check;
                SrcA = $urandom; SrcB = $urandom; #1; check;
            end
        end
        for (i = 0; i < 800; i = i + 1) begin
            Operation = $urandom; SrcA = $urandom; SrcB = $urandom; #1; check;
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
