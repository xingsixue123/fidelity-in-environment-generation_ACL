module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [1:0] wave_choice,
    output logic [4:0] wave
);
reg [1:0] previous;integer square_count;reg square_high,up;
always @(posedge clk or negedge rst_n)
if(!rst_n) begin wave<=0;previous<=0;square_count<=0;square_high<=0;up<=0;end
else begin
previous<=wave_choice;
case(wave_choice)
0:begin
if(previous!=0) begin square_count<=1;square_high<=0;end
else if(square_count==10) begin square_count<=1;square_high<=~square_high;wave<=square_high?0:20;end
else square_count<=square_count+1;
end
1:begin wave<=wave==20?0:wave+1'b1; square_count<=0;up<=0;end
2:begin
square_count<=0;
if(wave==0) begin wave<=1;up<=1;end
else if(wave==20 || previous!=2 || !up) begin wave<=wave-1'b1;up<=0;end
else wave<=wave+1'b1;
end
endcase
end
endmodule
