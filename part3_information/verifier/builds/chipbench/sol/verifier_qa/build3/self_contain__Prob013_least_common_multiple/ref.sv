module RefModule (input wire clk, input wire rst_n, input wire [7:0] A, input wire [7:0] B, input wire vld_in, output logic [15:0] lcm_out, output logic [7:0] mcd_out, output logic vld_out);
logic [7:0] x,y,aa,bb; logic [1:0] state; always @(posedge clk or negedge rst_n) if(!rst_n) begin x<=0;y<=0;aa<=0;bb<=0;state<=0;lcm_out<=0;mcd_out<=0;vld_out<=0;end else begin vld_out<=0; case(state) 0:if(vld_in) begin x<=A;y<=B;aa<=A;bb<=B;state<=1;end 1:if(x==y) state<=2; else if(x>y) x<=x-y; else y<=y-x; 2:begin mcd_out<=x; lcm_out<=(aa*bb)/x;vld_out<=1;state<=0;end endcase end
endmodule
