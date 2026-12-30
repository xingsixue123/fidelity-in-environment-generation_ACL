`timescale 1ns/1ps
module RefModule(
    input wire clk,
    input wire rst,
    input wire signed_div_i,
    input wire [31:0] opdata1_i,
    input wire [31:0] opdata2_i,
    input wire start_i,
    input wire annul_i,
    output logic [63:0] result_o,
    output logic ready_o);
integer state,iteration;
reg [31:0] quotient,remainder;
wire [31:0] magnitude1=(signed_div_i&&opdata1_i[31])?(~opdata1_i+32'd1):opdata1_i;
wire [31:0] magnitude2=(signed_div_i&&opdata2_i[31])?(~opdata2_i+32'd1):opdata2_i;
always @(posedge clk)
 if(rst) begin state<=0; iteration<=0; quotient<=0; remainder<=0; result_o<=0; ready_o<=0; end
 else case(state)
  0: begin
   ready_o<=0; result_o<=0;
   if(start_i) begin
    iteration<=0;
    if(opdata2_i==0) begin quotient<=0; remainder<=0; state<=3; end
    else begin quotient<=magnitude1/magnitude2; remainder<=magnitude1%magnitude2; state<=1; end
   end
  end
  1:if(annul_i) begin state<=0; ready_o<=0; result_o<=0; end
    else if(iteration==32) begin
     if(signed_div_i && (opdata1_i[31]^opdata2_i[31])) quotient<=~quotient+32'd1;
     if(signed_div_i && opdata1_i[31]) remainder<=~remainder+32'd1;
     state<=2;
    end else iteration<=iteration+1;
  2:if(start_i) begin result_o<={remainder,quotient}; ready_o<=1; state<=4; end
    else begin state<=0; ready_o<=0; result_o<=0; end
  3:state<=2;
  4:if(!start_i) begin state<=0; ready_o<=0; result_o<=0; end
 endcase
endmodule
