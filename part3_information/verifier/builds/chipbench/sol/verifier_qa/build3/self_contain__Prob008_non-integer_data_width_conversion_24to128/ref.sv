module RefModule (input wire clk, input wire rst_n, input wire valid_in, input wire [23:0] data_in, output logic valid_out, output logic [127:0] data_out);
logic [383:0] sh; logic [3:0] n; always @(posedge clk or negedge rst_n) if(!rst_n) begin sh<=0; n<=0; valid_out<=0; data_out<=0; end else begin valid_out<=0; if(valid_in) begin sh<={sh[359:0],data_in}; n<=n+1'b1; case(n) 5: begin data_out<={sh[119:0],data_in[23:16]}; valid_out<=1; end 10: begin data_out<={sh[111:0],data_in[23:8]}; valid_out<=1; end 15: begin data_out<={sh[103:0],data_in}; valid_out<=1; end endcase end end
endmodule
