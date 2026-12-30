module RefModule(input clk, input rst_n, input valid_in, input [23:0] data_in, output logic valid_out, output logic [127:0] data_out);
reg [3:0] count; reg [127:0] shift_; always @(posedge clk or negedge rst_n) if(!rst_n) begin count<=0;shift_<=0;valid_out<=0;data_out<=0;end else begin valid_out<=0;if(valid_in) begin shift_<={shift_[103:0],data_in}; case(count) 5:begin data_out<={shift_[119:0],data_in[23:16]};valid_out<=1;end 10:begin data_out<={shift_[111:0],data_in[23:8]};valid_out<=1;end 15:begin data_out<={shift_[103:0],data_in};valid_out<=1;end endcase count<=count+1'b1;end end
endmodule
