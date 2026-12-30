module RefModule(input clk, input rst_n, input set, input [3:0] set_num, output logic zero, output logic [3:0] number);
reg [3:0] cnt;always @(posedge clk or negedge rst_n) if(!rst_n) begin cnt<=0;number<=0;zero<=0;end else begin cnt<=set?set_num:cnt+1'b1;number<=cnt;zero<=cnt==0;end
endmodule
