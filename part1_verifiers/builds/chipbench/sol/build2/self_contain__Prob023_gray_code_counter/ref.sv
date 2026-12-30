module RefModule(input clk, input rst_n, output logic [3:0] gray_out);
reg [3:0] binary;reg half_;always @(posedge clk or negedge rst_n) if(!rst_n) begin binary<=0;half_<=0;gray_out<=0;end else begin half_<=~half_;if(half_) begin binary<=binary+1'b1;gray_out<=((binary+4'd1)>>1)^(binary+4'd1);end end
endmodule
