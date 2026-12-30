module RefModule(input clk, input rst_n, input [1:0] wave_choice, output logic [4:0] wave);
reg [3:0] sq; reg tri_down; always @(posedge clk or negedge rst_n) if(!rst_n) begin wave<=0;sq<=0;tri_down<=1;end else case(wave_choice) 0:begin if(sq==9) begin sq<=0;wave<=wave==20?0:20;end else sq<=sq+1'b1;end 1:wave<=wave==20?0:wave+1'b1;2:if(tri_down) begin if(wave==0) begin wave<=1;tri_down<=0;end else wave<=wave-1'b1;end else begin if(wave==20) begin wave<=19;tri_down<=1;end else wave<=wave+1'b1;end default:wave<=wave;endcase
endmodule
