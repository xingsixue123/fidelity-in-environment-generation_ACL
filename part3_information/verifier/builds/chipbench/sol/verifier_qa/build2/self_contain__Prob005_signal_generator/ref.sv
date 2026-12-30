module RefModule(clk,rst_n,wave_choice,wave);
input clk;input rst_n;input [1:0] wave_choice;
output [4:0] wave;
reg [4:0] wave; reg [3:0] sq; reg up; reg [1:0] prev; always @(posedge clk or negedge rst_n) if(!rst_n) begin wave<=0; sq<=0; up<=0; prev<=3; end else begin prev<=wave_choice; case(wave_choice) 0: begin if(prev!=0) sq<=1; else if(sq==9) begin sq<=0; wave<=wave==20?0:20; end else sq<=sq+1'b1; end 1: wave<=wave==20?0:wave+1'b1; 2: if(prev!=2 || !up) begin if(wave==0) begin up<=1; wave<=1; end else wave<=wave-1'b1; end else begin if(wave==20) begin up<=0; wave<=19; end else wave<=wave+1'b1; end endcase end
endmodule
