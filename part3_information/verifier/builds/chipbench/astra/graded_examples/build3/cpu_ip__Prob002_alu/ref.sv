`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire [31:0] SrcA,
    input wire [31:0] SrcB,
    input wire [3:0] Operation,
    output logic [31:0] ALUResult
);
always @* begin
 case(Operation)
  0: ALUResult=SrcA&SrcB; 1: ALUResult=SrcA|SrcB; 2: ALUResult=SrcA+SrcB;
  3: ALUResult=SrcA^SrcB; 4: ALUResult=SrcA<<SrcB[4:0]; 5: ALUResult=SrcA>>SrcB[4:0];
  6: ALUResult=SrcA-SrcB; 7: ALUResult=$signed(SrcA)>>>SrcB[4:0];
  8: ALUResult=(SrcA==SrcB); 9: ALUResult=(SrcA!=SrcB); 10: ALUResult=1;
  12: ALUResult=($signed(SrcA)<$signed(SrcB)); 13: ALUResult=($signed(SrcA)>=$signed(SrcB));
  14: ALUResult=(SrcA<SrcB); 15: ALUResult=(SrcA>=SrcB); default: ALUResult=0;
 endcase
end
endmodule
