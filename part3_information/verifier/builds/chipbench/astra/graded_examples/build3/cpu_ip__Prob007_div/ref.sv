`timescale 1ns/1ps
// Behavioral oracle; all values are compared after event-queue settling.
module RefModule(
    input wire clk,
    input wire rst,
    input wire signed_div_i,
    input wire [31:0] opdata1_i,
    input wire [31:0] opdata2_i,
    input wire start_i,
    input wire annul_i,
    output logic [63:0] result_o,
    output logic ready_o
);
integer state,elapsed;reg zero_div;
reg [31:0] quotient,remainder,final_q,final_r;
wire [31:0] abs_a=(signed_div_i&&opdata1_i[31])?(~opdata1_i+32'd1):opdata1_i;
wire [31:0] abs_b=(signed_div_i&&opdata2_i[31])?(~opdata2_i+32'd1):opdata2_i;
always @(posedge clk)
 if(rst)begin state<=0;elapsed<=0;ready_o<=0;result_o<=0;zero_div<=0;quotient<=0;remainder<=0;final_q<=0;final_r<=0;end
 else case(state)
  0:begin
   ready_o<=0;result_o<=0;
   if(start_i&&!annul_i)begin
    state<=1;elapsed<=0;zero_div<=(opdata2_i==0);
    quotient<=(abs_b==0)?0:abs_a/abs_b;remainder<=(abs_b==0)?0:abs_a%abs_b;
    final_q<=0;final_r<=0;
   end
  end
  1:begin
   if(annul_i)state<=0;
   else begin
    elapsed<=elapsed+1;
    if(!zero_div&&elapsed==32)begin
     final_q<=(signed_div_i&&(opdata1_i[31]^opdata2_i[31]))?-quotient:quotient;
     final_r<=(signed_div_i&&opdata1_i[31])?-remainder:remainder;
    end
    if(elapsed==(zero_div?1:33))begin
     if(start_i)begin state<=2;ready_o<=1;result_o<={final_r,final_q};end
     else state<=0;
    end
   end
  end
  2:if(!start_i)begin state<=0;ready_o<=0;result_o<=0;end
 endcase
endmodule
