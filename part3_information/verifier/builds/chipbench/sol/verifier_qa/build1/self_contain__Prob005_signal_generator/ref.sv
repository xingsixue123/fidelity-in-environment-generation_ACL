module RefModule(input wire clk,
input wire rst_n,
input wire [1:0] wave_choice,
output logic [4:0] wave);
reg [3:0] sq; reg up; reg [1:0] prev_choice; always @(posedge clk or negedge rst_n) if(!rst_n) begin wave<=0; sq<=0; up<=0; prev_choice<=3; end else begin prev_choice<=wave_choice;case(wave_choice) 0: begin if(prev_choice!=0) sq<=1;else if(sq==9) begin sq<=0; wave<=wave==20?0:20; end else sq<=sq+1'b1; end 1: wave<=wave==20?0:wave+1'b1; 2: if(prev_choice!=2 || !up) begin if(wave==0) begin up<=1; wave<=1; end else begin up<=0;wave<=wave-1'b1;end end else if(wave==20) begin up<=0; wave<=19; end else wave<=wave+1'b1; endcase end
endmodule
