// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [1:0] wave_choice,
    output logic [4:0] wave);
integer square_count;
reg square_high, down;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin wave<=0; square_count<=0; square_high<=0; down<=1; end
 else begin
   if(wave_choice!=0) begin square_count<=0; square_high<=0; end
   if(wave_choice!=2) down<=1;
   case(wave_choice)
    0: if(square_count==9) begin square_count<=0; square_high<=!square_high; wave<=square_high ? 0:20; end
       else square_count<=square_count+1;
    1: wave<=wave==20 ? 0:wave+1;
    2: if(wave==0) begin down<=0; wave<=1; end
       else if(wave==20) begin down<=1; wave<=19; end
       else wave<=down ? wave-1:wave+1;
   endcase
 end
endmodule
