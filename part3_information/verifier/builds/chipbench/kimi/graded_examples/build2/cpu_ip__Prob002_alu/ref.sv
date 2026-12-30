module RefModule(input [31:0] SrcA,SrcB,input [3:0] Operation,output reg [31:0] ALUResult);
always @* case(Operation)
  0:ALUResult=SrcA&SrcB; 1:ALUResult=SrcA|SrcB; 2:ALUResult=SrcA+SrcB;
  3:ALUResult=SrcA^SrcB; 4:ALUResult=SrcA<<SrcB[4:0]; 5:ALUResult=SrcA>>SrcB[4:0];
  6:ALUResult=SrcA-SrcB; 7:ALUResult=$signed(SrcA)>>>SrcB[4:0];
  8:ALUResult=(SrcA==SrcB)?32'd1:0; 9:ALUResult=(SrcA!=SrcB)?32'd1:0;
  10:ALUResult=32'd1; 12:ALUResult=($signed(SrcA)<$signed(SrcB))?32'd1:0;
  13:ALUResult=($signed(SrcA)>=$signed(SrcB))?32'd1:0;
  14:ALUResult=(SrcA<SrcB)?32'd1:0; 15:ALUResult=(SrcA>=SrcB)?32'd1:0;
  default:ALUResult=0;
endcase
endmodule
