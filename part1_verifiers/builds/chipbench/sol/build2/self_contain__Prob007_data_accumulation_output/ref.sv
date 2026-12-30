module RefModule(input clk, input rst_n, input [7:0] data_in, input valid_a, input ready_b, output logic ready_a, output logic valid_b, output logic [9:0] data_out);
reg [1:0] count; assign ready_a=rst_n&&(!valid_b||ready_b); always @(posedge clk or negedge rst_n) if(!rst_n) begin count<=0;valid_b<=0;data_out<=0;end else if(ready_a) begin if(valid_b&&ready_b) valid_b<=0;if(valid_a) begin if(count==0) data_out<=data_in; else data_out<=data_out+data_in; if(count==3) begin count<=0;valid_b<=1;end else count<=count+1'b1;end end
endmodule
