// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst,
    input wire signed_div_i,
    input wire [32-1:0] opdata1_i,
    input wire [32-1:0] opdata2_i,
    input wire start_i,
    input wire annul_i,
    output logic [64-1:0] result_o,
    output logic ready_o
);
reg busy,zero_div;
integer age;
reg [31:0] dividend,divisor;
reg [63:0] corrected;
reg [31:0] q,r;
always @(posedge clk) begin
 if(rst) begin busy<=0; zero_div<=0; age<=0; dividend<=0; divisor<=0; corrected<=0; result_o<=0; ready_o<=0; end
 else if(ready_o) begin
  if(!start_i) begin ready_o<=0; result_o<=0; end
 end else if(busy) begin
  if(annul_i) begin busy<=0; result_o<=0; ready_o<=0; end
  else begin
   age<=age+1;
   if(!zero_div && age==32) begin
    q=dividend/divisor; r=dividend%divisor;
    if(signed_div_i && (opdata1_i[31]^opdata2_i[31])) q=-q;
    if(signed_div_i && opdata1_i[31]) r=-r;
    corrected<={r,q};
   end
   if((zero_div && age==1) || (!zero_div && age==33)) begin
    busy<=0;
    if(start_i) begin ready_o<=1; result_o<=zero_div?64'd0:corrected; end
   end
  end
 end else if(start_i && !annul_i) begin
  busy<=1; age<=0; zero_div<=opdata2_i==0;
  dividend<=(signed_div_i && opdata1_i[31])?-opdata1_i:opdata1_i;
  divisor<=(signed_div_i && opdata2_i[31])?-opdata2_i:opdata2_i;
 end
end
endmodule
