// Reference behavior derived from prompt.txt and the owner clarifications.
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
integer state,age;
reg [31:0] quotient,remainder;
wire [31:0] magnitude1=(signed_div_i && opdata1_i[31]) ? -opdata1_i:opdata1_i;
wire [31:0] magnitude2=(signed_div_i && opdata2_i[31]) ? -opdata2_i:opdata2_i;
always @(posedge clk)
 if(rst) begin state<=0; age<=0; quotient<=0; remainder<=0; result_o<=0; ready_o<=0; end
 else case(state)
  0:begin
    result_o<=0; ready_o<=0;
    if(start_i) begin
      age<=0;
      if(opdata2_i==0) begin state<=2; quotient<=0; remainder<=0; end
      else begin state<=1; quotient<=magnitude1/magnitude2; remainder<=magnitude1%magnitude2; end
    end
  end
  1:if(annul_i) begin state<=0; ready_o<=0; result_o<=0; end
    else if(age==32) begin
      if(signed_div_i && (opdata1_i[31]^opdata2_i[31])) quotient<=-quotient;
      if(signed_div_i && opdata1_i[31]) remainder<=-remainder;
      state<=3;
    end else age<=age+1;
  2:state<=3;
  3:if(start_i) begin ready_o<=1; result_o<={remainder,quotient}; end
    else begin state<=0; ready_o<=0; result_o<=0; end
 endcase
endmodule
