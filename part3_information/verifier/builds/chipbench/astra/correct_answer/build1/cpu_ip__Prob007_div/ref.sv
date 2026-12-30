// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input clk,
    input rst,
    input signed_div_i,
    input [31:0] opdata1_i,
    input [31:0] opdata2_i,
    input start_i,
    input annul_i,
    output reg [63:0] result_o,
    output reg ready_o
);
integer remaining;reg active,zero_div;reg [31:0] magnitude_q,magnitude_r;reg [63:0] pending;
 reg [31:0] abs_a,abs_b;
 always @(posedge clk)if(rst)begin remaining<=0;active<=0;zero_div<=0;ready_o<=0;result_o<=0;magnitude_q<=0;magnitude_r<=0;pending<=0;end
 else if(ready_o)begin if(!start_i||annul_i)begin ready_o<=0;result_o<=0;end end
 else if(active)begin
 if(annul_i)begin active<=0;remaining<=0;end
 else if(remaining==1)begin active<=0;if(start_i)begin ready_o<=1;result_o<=zero_div?64'd0:pending;end end
 else begin remaining<=remaining-1;if(remaining==2&&!zero_div)pending<={
 (signed_div_i&&opdata1_i[31])?(32'd0-magnitude_r):magnitude_r,
 (signed_div_i&&(opdata1_i[31]^opdata2_i[31]))?(32'd0-magnitude_q):magnitude_q};end end
 else if(start_i)begin
 abs_a=(signed_div_i&&opdata1_i[31])?-opdata1_i:opdata1_i;
 abs_b=(signed_div_i&&opdata2_i[31])?-opdata2_i:opdata2_i;
 zero_div<=(opdata2_i==0);remaining<=opdata2_i==0?2:34;active<=1;
 magnitude_q<=abs_b==0?0:abs_a/abs_b;magnitude_r<=abs_b==0?0:abs_a%abs_b;end
endmodule
