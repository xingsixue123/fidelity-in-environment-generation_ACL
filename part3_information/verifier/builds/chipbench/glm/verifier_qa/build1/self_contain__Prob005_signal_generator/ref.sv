module RefModule(input clk,input rst_n,input [1:0] wave_choice,output logic [4:0] wave);
  logic [1:0] mode; logic [4:0] square_count; logic down;
  always @(posedge clk or negedge rst_n) begin
    if(!rst_n) begin wave<=0;mode<=0;square_count<=0;down<=0; end
    else begin
      if(mode!=wave_choice && wave_choice!=2'd3) begin
        mode<=wave_choice; square_count<=0;
        down<=(wave_choice==2 && wave!=0);
      end else begin
        case(mode)
          0: begin
            square_count<=(square_count==19)?0:square_count+1;
            if(square_count==9) wave<=20; else if(square_count==19) wave<=0;
          end
          1: wave<=(wave==20)?0:wave+1;
          2: begin
            if(down) begin
              if(wave==0) begin wave<=1; down<=0; end else wave<=wave-1;
            end else begin
              if(wave==20) begin wave<=19; down<=1; end else wave<=wave+1;
            end
          end
          default: wave<=wave;
        endcase
      end
    end
  end
endmodule
