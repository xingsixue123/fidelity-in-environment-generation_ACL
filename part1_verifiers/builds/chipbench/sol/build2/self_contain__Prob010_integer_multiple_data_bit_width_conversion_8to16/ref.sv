module RefModule(input clk, input rst_n, input valid_in, input [7:0] data_in, output logic valid_out, output logic [15:0] data_out);
reg pending;reg [7:0] first_;always @(posedge clk or negedge rst_n) if(!rst_n) begin pending<=0;first_<=0;valid_out<=0;data_out<=0;end else begin valid_out<=0;if(valid_in) if(!pending) begin first_<=data_in;pending<=1;end else begin data_out<={first_,data_in};valid_out<=1;pending<=0;end end
endmodule
