module RefModule(input wire clk,
input wire rst,
input wire signed_div_i,
input wire [31:0] opdata1_i,
input wire [31:0] opdata2_i,
input wire start_i,
input wire annul_i,
output logic [63:0] result_o,
output logic ready_o);
reg [1:0] state;reg [5:0] count;reg [31:0] mag1,mag2;reg signq,signr,signedlast;reg [31:0] q,r;always @(posedge clk) if(rst) begin state<=0;count<=0;mag1<=0;mag2<=0;signq<=0;signr<=0;signedlast<=0;result_o<=0;ready_o<=0;end else case(state) 0:begin ready_o<=0;result_o<=0;if(start_i) begin mag1<=signed_div_i&&opdata1_i[31]?-opdata1_i:opdata1_i;mag2<=signed_div_i&&opdata2_i[31]?-opdata2_i:opdata2_i;count<=0;state<=opdata2_i==0?2:1;end end 1:if(annul_i) begin state<=0;ready_o<=0;result_o<=0;end else begin signq<=signed_div_i&&(opdata1_i[31]^opdata2_i[31]);signr<=signed_div_i&&opdata1_i[31];if(count==33) begin if(start_i) begin q=mag1/mag2;r=mag1%mag2;result_o<={signr?-r:r,signq?-q:q};ready_o<=1;state<=3;end else begin state<=0;ready_o<=0;result_o<=0;end end else count<=count+1'b1;end 2:begin if(count==1) begin ready_o<=1;result_o<=0;state<=3;end else count<=1;end 3:if(!start_i) begin state<=0;ready_o<=0;result_o<=0;end endcase
endmodule
