module RefModule(input clk, input rst_n, input valid_in, input [7:0] data_in, output logic valid_out, output logic [11:0] data_out);
reg [1:0] count;reg [7:0] first_,second_;always @(posedge clk or negedge rst_n) if(!rst_n) begin count<=0;first_<=0;second_<=0;valid_out<=0;data_out<=0;end else begin valid_out<=0;if(valid_in) case(count) 0:begin first_<=data_in;count<=1;end 1:begin second_<=data_in;data_out<={first_,data_in[7:4]};valid_out<=1;count<=2;end 2:begin data_out<={second_[3:0],data_in};valid_out<=1;count<=0;end endcase end
endmodule
