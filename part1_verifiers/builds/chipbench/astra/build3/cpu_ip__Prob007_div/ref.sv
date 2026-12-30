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
integer remaining;reg busy;reg [31:0] quotient,remainder;
reg [31:0] magnitude_a,magnitude_b;
reg [63:0] final_value;
always @(posedge clk) begin
if(rst) begin busy<=0;remaining<=0;result_o<=0;ready_o<=0;quotient<=0;remainder<=0;final_value<=0;end
else if(ready_o) begin if(!start_i) begin ready_o<=0;result_o<=0;end end
else if(busy) begin
if(annul_i) begin busy<=0;remaining<=0;result_o<=0;ready_o<=0;end
else if(remaining==1) begin
busy<=0;remaining<=0;
if(start_i) begin ready_o<=1;result_o<=final_value;end
end else begin
remaining<=remaining-1;
if(remaining==2) begin
final_value[31:0]<=signed_div_i && (opdata1_i[31]^opdata2_i[31]) ? -quotient : quotient;
final_value[63:32]<=signed_div_i && opdata1_i[31] ? -remainder : remainder;
end
end
end else if(start_i && !annul_i) begin
busy<=1;
magnitude_a=(signed_div_i && opdata1_i[31]) ? -opdata1_i : opdata1_i;
magnitude_b=(signed_div_i && opdata2_i[31]) ? -opdata2_i : opdata2_i;
if(opdata2_i==0) begin quotient<=0;remainder<=0;final_value<=0;remaining<=2;end
else begin quotient<=magnitude_a/magnitude_b;remainder<=magnitude_a%magnitude_b;remaining<=34;end
end
end
endmodule
