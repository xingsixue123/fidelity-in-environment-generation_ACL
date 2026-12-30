module RefModule (input wire clk, input wire rst_n, input wire valid_in, input wire [7:0] data_in, output logic valid_out, output logic [11:0] data_out);
logic [1:0] n; logic [7:0] first; logic [3:0] low; always @(posedge clk or negedge rst_n) if(!rst_n) begin n<=0; first<=0; low<=0; valid_out<=0; data_out<=0; end else begin valid_out<=0; if(valid_in) case(n) 0: begin first<=data_in; n<=1; end 1: begin low<=data_in[3:0]; data_out<={first,data_in[7:4]}; valid_out<=1; n<=2; end 2: begin data_out<={low,data_in}; valid_out<=1; n<=0; end endcase end
endmodule
