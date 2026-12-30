module RefModule (input wire clk, input wire rst_n, output logic [3:0] gray_out);
logic [3:0] count; logic toggle; always @(posedge clk or negedge rst_n) if(!rst_n) begin count<=0;toggle<=0;gray_out<=0;end else begin toggle<=~toggle; if(toggle) begin count<=count+1'b1; gray_out<=((count+1'b1)>>1)^(count+1'b1); end end
endmodule
