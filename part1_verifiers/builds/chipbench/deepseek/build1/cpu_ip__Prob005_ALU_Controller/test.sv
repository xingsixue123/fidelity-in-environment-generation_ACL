`timescale 1ns/1ps
module tb;
    reg [1:0] ALUOp; reg [6:0] Funct7; reg [2:0] Funct3;
    wire [3:0] Operation_r, Operation_d;
    wire [3:0] all_r=Operation_r, all_d=Operation_d;
    RefModule r(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_r));
    TopModule d(.ALUOp(ALUOp),.Funct7(Funct7),.Funct3(Funct3),.Operation(Operation_d));
    integer errors=0, samples=0, i,j;
    reg [6:0] f7 [0:5];
    task check; begin
        samples=samples+1;
        if (all_r !== all_d) begin
            errors=errors+1;
            if (errors<=20) $display("MISMATCH t=%0t ALUOp=%b F7=%b F3=%b ref=%b dut=%b",$time,ALUOp,Funct7,Funct3,all_r,all_d);
        end
    end endtask
    initial begin
        f7[0]=0; f7[1]=7'b0100000; f7[2]=7'b0000001; f7[3]=7'b0100001; f7[4]=7'b1111111; f7[5]=7'b0010000;
        ALUOp=0;Funct7=0;Funct3=0;
        for (i=0;i<4;i=i+1) for (j=0;j<8;j=j+1) begin
            ALUOp=i; Funct3=j;
            Funct7=0; #1; check;
            Funct7=7'b0100000; #1; check;
            Funct7=7'b1010101; #1; check;
        end
        for (i=0;i<2000;i=i+1) begin
            ALUOp=$urandom; Funct3=$urandom; Funct7=f7[$urandom%6]; #1; check;
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
