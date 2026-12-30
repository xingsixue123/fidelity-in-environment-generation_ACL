`timescale 1ns/1ps
module tb;
    reg [31:0] SrcA, SrcB;
    reg [3:0] Operation;
    wire [31:0] ref_y, dut_y;
    integer errors=0, samples=0, op, i;
    RefModule r(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(ref_y));
    TopModule d(.SrcA(SrcA),.SrcB(SrcB),.Operation(Operation),.ALUResult(dut_y));
    initial begin
        for (op=0; op<16; op=op+1) begin
            if (op != 11) begin
                for (i=0; i<40; i=i+1) begin
                    Operation=op;
                    case (i)
                        0: begin SrcA=0; SrcB=0; end
                        1: begin SrcA=32'hffffffff; SrcB=0; end
                        2: begin SrcA=32'h80000000; SrcB=1; end
                        3: begin SrcA=32'h7fffffff; SrcB=32'hffffffff; end
                        4: begin SrcA=32'h80000000; SrcB=31; end
                        default: begin SrcA=$urandom; SrcB=$urandom; end
                    endcase
                    #1; samples=samples+1;
                    if (ref_y !== (ref_y ^ dut_y ^ ref_y)) errors=errors+1;
                end
            end
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
