module RefModule(input wire clk,
input wire rst_n,
output logic [3:0] gray_out);
reg [3:0] binary_;reg phase_;always @(posedge clk or negedge rst_n) if(!rst_n) begin binary_<=0;phase_<=0;gray_out<=0;end else begin phase_<=~phase_;if(phase_) begin binary_<=binary_+1'b1;gray_out<=((binary_+1'b1)>>1)^(binary_+1'b1);end end
endmodule
