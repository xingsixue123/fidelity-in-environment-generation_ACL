`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire clk,
    input wire rst,
    input wire signed_div_i,
    input wire [31:0] opdata1_i,
    input wire [31:0] opdata2_i,
    input wire start_i,
    input wire annul_i,
    output reg [63:0] result_o,
    output reg ready_o
);
integer left;reg busy;reg [31:0] quotient,remainder;reg [31:0] mag1,mag2;
always @(posedge clk)begin
if(rst)begin left<=0;busy<=0;ready_o<=0;result_o<=0;quotient<=0;remainder<=0;end
else if(ready_o)begin if(!start_i)begin ready_o<=0;result_o<=0;end end
else if(busy)begin
 if(annul_i)begin busy<=0;left<=0;end
 else if(left==1)begin
 busy<=0;
 if(start_i)begin ready_o<=1;result_o<={remainder,quotient};end
 end else begin
 left<=left-1;
 if(left==2)begin
 if(signed_div_i && opdata1_i[31])remainder<=~remainder+32'd1;
 if(signed_div_i && (opdata1_i[31]^opdata2_i[31]))quotient<=~quotient+32'd1;
 end
 end
end else if(start_i && !annul_i)begin
 mag1=(signed_div_i && opdata1_i[31])?(~opdata1_i+32'd1):opdata1_i;
 mag2=(signed_div_i && opdata2_i[31])?(~opdata2_i+32'd1):opdata2_i;
 quotient<=(mag2==0)?0:mag1/mag2;remainder<=(mag2==0)?0:mag1%mag2;
 left<=(mag2==0)?2:34;busy<=1;
end
end
endmodule
