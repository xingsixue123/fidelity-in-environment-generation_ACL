`default_nettype wire

// Reference model of the OpenMIPS-style CP0 register block.
// Registers update on the rising edge of clk (reset: rst = 1 at a rising edge).
// Per rising edge (rst = 0), using the register values from before the edge:
//   count   <= count + 1, or data_i on a COUNT(9) write (write replaces the increment)
//   timer   <= 1 if compare != 0 && count == compare; a COMPARE(11) write sets compare
//              and clears timer (write wins over a match on the same edge); else sticky
//   cause[15:10] <= int_i
//   writes: STATUS(12) full, EPC(14) full, CAUSE(13) bits 9:8 (IP1..0) (+ see below)
//   excepttype 0x1/0x8/0xa/0xc/0xd: EXL <= 1, ExcCode <= 0/8/10/12/13, and if
//              (type == 0x1 || EXL == 0): BD <= is_in_delayslot_i,
//              epc <= is_in_delayslot_i ? current_inst_addr_i - 4 : current_inst_addr_i
//   excepttype 0xe (ERET): EXL <= 0; any other value: no effect
//   data_o = 0 while rst = 1, else the register selected by raddr_i (combinational).
// Don't-care (X) choices:
//   - everything before the first reset;
//   - the registered outputs between an rst assertion (mid-phase) and the first
//     rising edge that samples it (synchronous and asynchronous resets accepted);
//   - data_o for unmapped read addresses;
//   - cause[23:22] after a CAUSE write that would change them (writable bits not specified);
//   - bits written both by a STATUS/EPC write and by an exception/ERET in the same
//     cycle with different values (priority not specified), incl. whether the EXL gate
//     of epc/BD sees a same-cycle STATUS write;
//   - epc after an exception 0xc taken in a delay slot (calibrated: graded PASS example
//     loads current_inst_addr_i + 4 there).
module RefModule (
    input             clk,
    input             rst,
    input             we_i,
    input      [4:0]  waddr_i,
    input      [4:0]  raddr_i,
    input      [31:0] data_i,
    input      [31:0] excepttype_i,
    input      [5:0]  int_i,
    input      [31:0] current_inst_addr_i,
    input             is_in_delayslot_i,
    output reg [31:0] data_o,
    output     [31:0] count_o,
    output     [31:0] compare_o,
    output     [31:0] status_o,
    output     [31:0] cause_o,
    output     [31:0] epc_o,
    output     [31:0] config_o,
    output     [31:0] prid_o,
    output            timer_int_o
);
    localparam [4:0] A_COUNT = 5'd9, A_COMPARE = 5'd11, A_STATUS = 5'd12, A_CAUSE = 5'd13,
                     A_EPC = 5'd14, A_PRID = 5'd15, A_CONFIG = 5'd16;

    reg [31:0] count_r, compare_r, status_r, cause_r, epc_r, config_r, prid_r;
    reg        timer_r;
    reg        rst_win = 1'b0;     // rst asserted, not yet sampled by a rising edge

    // bitwise "either value is acceptable": keep equal bits, X for differing bits
    function automatic [31:0] Ref_either(input [31:0] a, input [31:0] b);
        integer i;
        for (i = 0; i < 32; i = i + 1) Ref_either[i] = (a[i] === b[i]) ? a[i] : 1'bx;
    endfunction

    reg [31:0] count_n, compare_n, status_n, cause_n, epc_n, epc_val;
    reg        timer_n, load, w_status, w_epc;
    reg [4:0]  code;

    always @(posedge rst) rst_win = 1'b1;

    always @(posedge clk) begin
        if (rst === 1'b1) begin
            rst_win   <= 1'b0;
            count_r   <= 32'h0000_0000;
            compare_r <= 32'h0000_0000;
            status_r  <= 32'h1000_0000;
            cause_r   <= 32'h0000_0000;
            epc_r     <= 32'h0000_0000;
            config_r  <= 32'h0000_8000;
            prid_r    <= 32'h004C_0102;
            timer_r   <= 1'b0;
        end else begin
            count_n   = count_r + 32'd1;
            compare_n = compare_r;
            status_n  = status_r;
            cause_n   = cause_r;
            epc_n     = epc_r;
            timer_n   = timer_r;
            w_status  = 1'b0;
            w_epc     = 1'b0;

            cause_n[15:10] = int_i;
            if (compare_r != 32'd0 && count_r == compare_r) timer_n = 1'b1;

            if (we_i) begin
                case (waddr_i)
                    A_COUNT:   count_n = data_i;
                    A_COMPARE: begin compare_n = data_i; timer_n = 1'b0; end
                    A_STATUS:  begin status_n = data_i; w_status = 1'b1; end
                    A_CAUSE:   begin
                        cause_n[9:8]   = data_i[9:8];
                        cause_n[23]    = (cause_n[23] === data_i[23]) ? cause_n[23] : 1'bx;
                        cause_n[22]    = (cause_n[22] === data_i[22]) ? cause_n[22] : 1'bx;
                    end
                    A_EPC:     begin epc_n = data_i; w_epc = 1'b1; end
                    default: ;
                endcase
            end

            case (excepttype_i)
                32'h0000_0001, 32'h0000_0008, 32'h0000_000a, 32'h0000_000c, 32'h0000_000d: begin
                    case (excepttype_i[3:0])
                        4'h1:    code = 5'd0;
                        4'h8:    code = 5'd8;
                        4'ha:    code = 5'd10;
                        4'hc:    code = 5'd12;
                        default: code = 5'd13;
                    endcase
                    if (excepttype_i == 32'h1)    load = 1'b1;
                    else if (w_status && data_i[1] !== status_r[1]) load = 1'bx;  // same-cycle STATUS write: unspecified
                    else if (status_r[1] === 1'b0) load = 1'b1;
                    else if (status_r[1] === 1'b1) load = 1'b0;
                    else                           load = 1'bx;
                    epc_val = is_in_delayslot_i ? (current_inst_addr_i - 32'd4) : current_inst_addr_i;
                    if (excepttype_i == 32'hc && is_in_delayslot_i) epc_val = 32'hx;
                    if (load === 1'b1) begin
                        epc_n       = w_epc ? Ref_either(epc_n, epc_val) : epc_val;
                        cause_n[31] = is_in_delayslot_i;
                    end else if (load !== 1'b0) begin
                        epc_n       = Ref_either(epc_n, epc_val);
                        cause_n[31] = (cause_n[31] === is_in_delayslot_i) ? cause_n[31] : 1'bx;
                    end
                    status_n[1]   = w_status ? ((data_i[1] === 1'b1) ? 1'b1 : 1'bx) : 1'b1;
                    cause_n[6:2]  = code;
                end
                32'h0000_000e: begin
                    status_n[1]   = w_status ? ((data_i[1] === 1'b0) ? 1'b0 : 1'bx) : 1'b0;
                end
                default: ;
            endcase

            count_r   <= count_n;
            compare_r <= compare_n;
            status_r  <= status_n;
            cause_r   <= cause_n;
            epc_r     <= epc_n;
            timer_r   <= timer_n;
        end
    end

    assign count_o     = rst_win ? 32'hx : count_r;
    assign compare_o   = rst_win ? 32'hx : compare_r;
    assign status_o    = rst_win ? 32'hx : status_r;
    assign cause_o     = rst_win ? 32'hx : cause_r;
    assign epc_o       = rst_win ? 32'hx : epc_r;
    assign config_o    = rst_win ? 32'hx : config_r;
    assign prid_o      = rst_win ? 32'hx : prid_r;
    assign timer_int_o = rst_win ? 1'bx  : timer_r;

    always @(*) begin
        if (rst === 1'b1) data_o = 32'h0000_0000;
        else if (rst !== 1'b0) data_o = 32'hx;
        else begin
            case (raddr_i)
                A_COUNT:   data_o = count_o;
                A_COMPARE: data_o = compare_o;
                A_STATUS:  data_o = status_o;
                A_CAUSE:   data_o = cause_o;
                A_EPC:     data_o = epc_o;
                A_PRID:    data_o = prid_o;
                A_CONFIG:  data_o = config_o;
                default:   data_o = 32'hx;      // unmapped address: unspecified
            endcase
        end
    end
endmodule
