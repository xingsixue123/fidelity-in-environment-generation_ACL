// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire [32-1:0] SrcA,
    input wire [32-1:0] SrcB,
    input wire [4-1:0] Operation,
    output logic [32-1:0] ALUResult
);
always @* case(Operation)
 0: ALUResult=SrcA&SrcB;
 1: ALUResult=SrcA|SrcB;
 2: ALUResult=SrcA+SrcB;
 3: ALUResult=SrcA^SrcB;
 4: ALUResult=SrcA<<SrcB[4:0];
 5: ALUResult=SrcA>>SrcB[4:0];
 6: ALUResult=SrcA-SrcB;
 7: ALUResult=$signed(SrcA)>>>SrcB[4:0];
 8: ALUResult={31'b0,SrcA==SrcB};
 9: ALUResult={31'b0,SrcA!=SrcB};
 10: ALUResult=1;
 12: ALUResult={31'b0,$signed(SrcA)<$signed(SrcB)};
 13: ALUResult={31'b0,$signed(SrcA)>=$signed(SrcB)};
 14: ALUResult={31'b0,SrcA<SrcB};
 15: ALUResult={31'b0,SrcA>=SrcB};
 default: ALUResult=0;
endcase
endmodule
