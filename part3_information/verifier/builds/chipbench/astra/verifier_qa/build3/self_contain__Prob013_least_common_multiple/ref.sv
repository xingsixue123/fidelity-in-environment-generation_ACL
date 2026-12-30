module RefModule #(parameter DATA_W=8)(
    input wire clk,
    input wire rst_n,
    input wire [DATA_W-1:0] A,
    input wire [DATA_W-1:0] B,
    input wire vld_in,
    output logic [2*DATA_W-1:0] lcm_out,
    output logic [DATA_W-1:0] mcd_out,
    output logic vld_out
);
reg [DATA_W-1:0] x,y;
reg [2*DATA_W-1:0] product;
integer state;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin x<=0;y<=0;product<=0;state<=0;vld_out<=0;lcm_out<=0;mcd_out<=0;end
 else begin
  vld_out<=0;
  case(state)
   0:if(vld_in) begin x<=A;y<=B;product<=A*B;state<=1;end
   1:if(x==y) state<=2;else if(x>y) x<=x-y;else y<=y-x;
   2:begin mcd_out<=x;lcm_out<=product/x;vld_out<=1;state<=0;end
  endcase
 end
endmodule
