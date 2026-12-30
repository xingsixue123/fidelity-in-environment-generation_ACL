module RefModule (input wire clk, input wire rst_n, input wire valid_a, input wire data_a, output logic ready_a, output logic valid_b, output logic [5:0] data_b);
integer n; logic [5:0] bits; always @(posedge clk or negedge rst_n) if(!rst_n) begin n<=0; bits<=0; ready_a<=0; valid_b<=0; data_b<=0; end else begin ready_a<=1; valid_b<=0; if(valid_a && ready_a) begin bits[n]<=data_a; if(n==5) begin data_b<={data_a,bits[4:0]}; valid_b<=1; n<=0; end else n<=n+1; end end
endmodule
