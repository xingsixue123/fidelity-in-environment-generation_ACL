module RefModule(input clk, input rst_n, input valid_a, input data_a, output logic ready_a, output logic valid_b, output logic [5:0] data_b);
reg [2:0] count; reg [5:0] bits_; always @(posedge clk or negedge rst_n) if(!rst_n) begin ready_a<=0;valid_b<=0;data_b<=0;count<=0;bits_<=0;end else begin ready_a<=1;valid_b<=0;if(valid_a&&ready_a) begin bits_[count]<=data_a;if(count==5) begin data_b<={data_a,bits_[4:0]};valid_b<=1;count<=0;end else count<=count+1'b1;end end
endmodule
